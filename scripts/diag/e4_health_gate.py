#!/usr/bin/env python3
"""E4：264 模型全量运行时健康闸门。

## 为什么这是 v2 计划里最该先做的
计划原文：
> ⚠️ **E 必须在 A-D 全绿之后**。否则会把 bug 复制 264 份。
> E4 全量闸门：通过率 ≥ 基线

现状（`plan_v2_audit.py` 实测）：E1 闸门全绿 ✅、E3 重导 264/264 ✅，但 **E4 从未做过**。
⇒ 264 个模型里**有多少在运行时是坏的，完全不知道**。这正是「Live2D 问题还没解决」的量化位置。

## E4 量什么（与 A3 基线不同，别混淆）
| | A3 基线 | E4 健康闸门（本脚本） |
|---|---|---|
| 目的 | 「改动前后有没有变坏」 | 「每个模型**自身**能不能用」 |
| 方法 | 逐动作冻结 + 逐 drawable 比对 | 单次加载 + 关键能力自检 |
| 判据 | 与基线文件 Δ | 每条断言独立 PASS/FAIL |
| 成本 | 每模型数分钟 | 每模型 ~10 秒 |

## 五条断言（每条都能独立判死）
| # | 断言 | 判据 |
|---|---|---|
| H1 | 页面加载成功 | `l2State` 非 null 且 `internalModel` 存在 |
| H2 | 动作组非空 | `motionGroups` 数 > 0 |
| H3 | **判定区可用** | `__L2_HITUSE().length` > 0（且 ≤ 登记数） |
| H4 | 判定区自命中 | 至少 1 个可用区，点其中心能返回自身 |
| H5 | 参数可读写 | `getParameterValueById` 读得到，写 1 个参数后值变化 |
| H6 | 画布非退化 | `cux > 0 && cuy > 0`（防 ppu=0 之类的静默错） |

## 为什么不用 gate_baseline 的冻结协议
E4 只判「能力有无」，不判「值对不对」。冻结是为逐值比对服务的，这里不需要，
省下的时间全部换成本覆盖率（264 个模型全跑，而不是抽样）。

## 泄漏防护（2026-11-04 三次整机事故的教训）
· **一次只跑 1 个模型**，跑完 `taskkill /F /T` 杀整棵树
· 每轮前后回读进程数，必须为 0
· 可用内存 < 1.2 GB 直接停

用法:
  py -3 scripts/diag/e4_health_gate.py                    # 全量 264
  py -3 scripts/diag/e4_health_gate.py --models ougen_8   # 单模型自检
  py -3 scripts/diag/e4_health_gate.py --limit 10         # 先跑 10 个验证流程
  py -3 scripts/diag/e4_health_gate.py --resume           # 断点续跑
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, '.diag', 'e4_health.json')
PP2_PREF = os.path.join(ROOT, '.diag', 'e4chrome')

BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

# 健康检查 JS：一次 RPC 拿全部结论
HEALTH_JS = r"""(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L) return JSON.stringify({ok:false, H1:false, why:'l2State null'});
    const im = (L.app && L.app.stage && L.app.stage.children[0])
               ? L.app.stage.children[0].internalModel : null;
    if(!im) return JSON.stringify({ok:false, H1:false, why:'no internalModel'});

    const core = im.coreModel;
    const ppu = im.pixelsPerUnit || 1;
    const cux = im.width/ppu, cuy = im.height/ppu;

    // H2 动作组
    const mm = im.motionManager || {};
    const groups = Object.keys(mm.motionGroups || {});

    // H3 判定区可用
    let use = [];
    try{ use = (window.__L2_HITUSE ? window.__L2_HITUSE() : []); }catch(e){}
    // 登记数（model3 + 补全）
    let nReg = 0;
    try{
      const ha = im.settings && im.settings.hitAreas;
      nReg = (ha && ha.length) ? ha.length : 0;
    }catch(e){}

    // H4 自命中：取第一个可用区，点它中心
    let selfHit = null, probeName = null;
    try{
      const byName = {};
      const ids = core._model ? core._model.drawables.ids : [];
      for(let i=0;i<ids.length;i++){ byName[String(ids[i]).toLowerCase()] = i; }
      for(const nm of use){
        const ix = byName[String(nm).toLowerCase()];
        if(ix===undefined) continue;
        const p = core.getDrawableVertexPositions(ix);
        if(!p || !p.length) continue;
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        const cx=(x0+x1)/2, cy=(y0+y1)/2;
        const hits = window.__L2_HITALL ? window.__L2_HITALL(cx,cy) : null;
        probeName = nm;
        selfHit = Array.isArray(hits)
          ? hits.some(h => String(h).toLowerCase() === String(nm).toLowerCase()) : null;
        break;
      }
    }catch(e){}

    // H5 参数可读写
    let paramTest = null;
    try{
      const pids = core._model ? core._model.parameters.ids : [];
      if(pids && pids.length){
        const pid = String(pids[0]);
        const before = core.getParameterValueById(pid);
        const min = core.getParameterMinimumValue(core.getParameterIndex ? core.getParameterIndex(pid) : 0);
        core.setParameterValueById(pid, (Math.abs(before) < 1e-6) ? 1 : 0);
        const after = core.getParameterValueById(pid);
        core.setParameterValueById(pid, before);   // 还原
        paramTest = {id: pid, before, after, changed: Math.abs(after-before) > 1e-6};
      }
    }catch(e){ paramTest = {err: ''+e}; }

    return JSON.stringify({
      ok:true,
      H1:true,
      H2: groups.length,
      groups: groups.length,
      H3: use.length,
      nReg,
      H4: selfHit,
      probeName,
      H5: paramTest,
      H6: (cux>0 && cuy>0),
      cux, cuy, ppu,
      nDrawables: (core._model ? core._model.drawables.count : 0),
      nParams: (core._model ? core._model.parameters.count : 0),
      nParts: (core._model ? core._model.parts.count : 0),
    });
  }catch(e){ return JSON.stringify({ok:false, why:''+e}); }
})()"""


# ---------------- 进程/内存工具 ----------------
def ps_run(script, timeout=90):
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or '').strip()
    except Exception:
        return ''


def pids_of_pref():
    pref = PP2_PREF.replace('\\', '\\\\')
    out = ps_run("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                 f"Where-Object {{ $_.CommandLine -like '*{pref}*' }} | "
                 "Select-Object -ExpandProperty ProcessId")
    return [int(x) for x in out.split() if x.strip().isdigit()]


def sweep():
    """清到 0：taskkill /F /T 整树 + 前缀兜底。"""
    for _ in range(3):
        pids = pids_of_pref()
        if not pids:
            return 0
        for pid in pids:
            try:
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            except Exception:
                pass
        time.sleep(1)
        pref = PP2_PREF.replace('\\', '\\\\')
        ps_run("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        time.sleep(1)
    return len(pids_of_pref())


def free_gb():
    try:
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = M()
        m.dwLength = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / (1024 ** 3)
    except Exception:
        return -1.0


# ---------------- 单模型检查 ----------------
def check_one(model, port, wait_s=45):
    """起浏览器 → 等模型就绪 → 跑 HEALTH_JS → 杀浏览器。返回 dict。"""
    import chrome_tree
    import websocket

    prof = os.path.join(PP2_PREF, model)
    os.makedirs(prof, exist_ok=True)
    sweep()

    url = f'{BASE_URL}?ship={model}&_t={int(time.time()*1000)}'
    try:
        chrome_tree.launch([
            P.CHROME, f'--remote-debugging-port={port}', '--remote-allow-origins=*',
            f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
            '--headless=new', '--window-size=1400,950', url,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        return {'model': model, 'ok': False, 'why': f'launch fail: {e}'}

    ws_url = None
    t0 = time.time()
    while time.time() - t0 < wait_s:
        try:
            for t in json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=2)):
                if 'gallery_v2' in (t.get('url') or '') and t.get('webSocketDebuggerUrl'):
                    ws_url = t['webSocketDebuggerUrl']
                    break
        except Exception:
            pass
        if ws_url:
            break
        time.sleep(0.4)
    if not ws_url:
        sweep()
        return {'model': model, 'ok': False, 'why': 'no page target'}

    try:
        ws = websocket.create_connection(ws_url, timeout=60)
    except Exception as e:
        sweep()
        return {'model': model, 'ok': False, 'why': f'ws fail: {e}'}

    mid = [0]

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:160]}
                return r.get('result', {}).get('value')

    # 等模型就绪（最多 40s）
    ready = None
    t1 = time.time()
    while time.time() - t1 < 40:
        time.sleep(0.7)
        v = ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
               "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
               "?L.app.stage.children[0].internalModel:null;"
               "return !!(im&&im.coreModel);})()")
        if v is True:
            ready = True
            break
    if not ready:
        try:
            ws.close()
        except Exception:
            pass
        sweep()
        load_s = time.time() - t0
        return {'model': model, 'ok': False, 'why': 'model not ready', 'load_s': round(load_s, 1)}

    h = ev(HEALTH_JS)
    try:
        ws.close()
    except Exception:
        pass
    sweep()

    out = {'model': model, 'load_s': round(time.time() - t0, 1), 'ok': False}
    if isinstance(h, str):
        try:
            d = json.loads(h)
        except Exception:
            d = {'ok': False, 'why': 'parse fail', 'raw': h[:120]}
    elif isinstance(h, dict):
        d = h
    else:
        d = {'ok': False, 'why': f'unexpected {type(h).__name__}', 'raw': str(h)[:120]}
    out.update(d)
    return out


def grade(d):
    """把一条结果判成 PASS / FAIL / PARTIAL，并给出失败项。"""
    if not d.get('ok') or not d.get('H1'):
        return 'FAIL', ['H1 加载失败']
    fails = []
    if d.get('H2', 0) <= 0:
        fails.append('H2 无动作组')
    if d.get('H3', 0) <= 0:
        fails.append('H3 无可用判定区')
    if d.get('H4') is not True:
        fails.append('H4 判定区自命中失败')
    p = d.get('H5') or {}
    if not p.get('changed'):
        fails.append('H5 参数不可写')
    if not d.get('H6'):
        fails.append('H6 画布退化')
    if not fails:
        return 'PASS', []
    # H1 过但其他失败 ⇒ PARTIAL（模型能开，功能有缺）
    return 'PARTIAL', fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default=None, help='逗号分隔')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--port', type=int, default=9700)
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()

    # 需要 P.CHROME
    import paths as P
    globals()['P'] = P

    l2d = os.path.join(ROOT, 'Output', 'Live2D')
    all_models = sorted(d for d in os.listdir(l2d) if os.path.isdir(os.path.join(l2d, d)))

    done = {}
    if a.resume and os.path.isfile(a.out):
        try:
            with open(a.out, encoding='utf-8') as f:
                done = json.load(f)
        except Exception:
            done = {}
    if a.models:
        models = [m.strip() for m in a.models.split(',') if m.strip()]
    else:
        models = [m for m in all_models if m not in done]
    if a.limit:
        models = models[:a.limit]

    print('=' * 92)
    print('E4：264 模型全量运行时健康闸门')
    print('=' * 92)
    print(f'总模型 {len(all_models)}  已有结果 {len(done)}  本轮跑 {len(models)}')
    print(f'输出 {a.out}')

    # 服务自检
    try:
        urllib.request.urlopen(BASE_URL, timeout=5).getcode()
    except Exception as e:
        print(f'✗ 服务不可用 {BASE_URL}: {e}')
        print('  先起服务：python -m http.server 8777 --directory Output')
        return 2

    t0 = time.time()
    for i, mk in enumerate(models, 1):
        fg = free_gb()
        if 0 < fg < 1.2:
            print(f'\n⛔ 可用内存 {fg:.2f} GB < 1.2 GB，停止（防整机卡死）')
            break
        d = check_one(mk, a.port + (i % 8) * 2)
        g, fails = grade(d)
        d['grade'] = g
        d['fails'] = fails
        done[mk] = d
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(done, f, ensure_ascii=False, indent=1)
        mark = {'PASS': '✅', 'PARTIAL': '⚠️', 'FAIL': '❌'}[g]
        extra = f'  {fails}' if fails else ''
        print(f'  [{i}/{len(models)}] {mk:<28} {mark} {g:<8}'
              f' H2={d.get("H2")} H3={d.get("H3")}/{d.get("nReg")} '
              f'参数={d.get("nParams")} 耗时{d.get("load_s","?")}s{extra}')
        sys.stdout.flush()

    # ---------- 汇总 ----------
    from collections import Counter
    cc = Counter(v.get('grade') for v in done.values())
    print('\n' + '=' * 92)
    print('E4 汇总')
    print(f'  已检查 {len(done)} / {len(all_models)}')
    for g in ('PASS', 'PARTIAL', 'FAIL'):
        print(f'  {g:<10}{cc.get(g, 0)}')
    if done:
        rate = cc.get('PASS', 0) / len(done) * 100
        print(f'  **通过率 {rate:.1f}%**')

    fails_by_item = Counter()
    for v in done.values():
        for f in (v.get('fails') or []):
            fails_by_item[f.split(' ')[0]] += 1
    if fails_by_item:
        print(f'\n  失败项分布: {dict(fails_by_item)}')

    bad = [(k, v) for k, v in done.items() if v.get('grade') == 'FAIL']
    if bad:
        print(f'\n  ❌ 加载失败的模型 {len(bad)} 个:')
        for k, v in bad[:15]:
            print(f'    {k}: {v.get("why")}')

    print(f'\n  耗时 {(time.time()-t0)/60:.1f} 分钟')
    print(f'  结果写入 {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
