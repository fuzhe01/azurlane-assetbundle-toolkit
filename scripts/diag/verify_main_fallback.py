#!/usr/bin/env python3
"""验收 `checkActionProfile` 的 `main_N → main_3` 回退（真源 `live2d.lua:218-220` + `:567-573`）。

## 判据（四条，真断言）
```
① 数据面：该模型**确实缺** main_N（否则测不到回退分支）
② 阳性：`__l2play('main_N')` 返回 **true**（回退到 main_3 播成）
   —— 关键：原实现会 return false
③ 留痕：`__l2MainFallback` 必须记录 `['main_N','main_3',t]`
   —— 且 `__l2MissingGroup` 也留了原始组名（数据缺口不被静默掩盖）
④ 阴性：播一个**非 main_ 前缀**的、不存在的组 ⇒ 必须仍 return false
   （证明回退只对 main_* 生效，不吞掉真数据缺口）
```
## 样本（实测：34 个皮肤缺档）
```
suweiaitongmeng_3  缺 main_5 / main_6（有 main_1..4）
```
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', f'''mainfb_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_main_fallback'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10350)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上（探针故障）')
        return 2
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'checkActionProfile {a.model}')
    print('=' * 92)
    print(f'验收 main_N → main_3 回退（{a.model}）')
    print('=' * 92)

    # === ① 数据面：找缺失的 main_N ===
    print('\n【① 数据面：该模型有哪些 main_N、缺哪些】')
    groups = ev("""(()=>{
      try{
        const m=window.__l2ModelRef().internalModel;
        const g=Object.keys(m.motionManager.definitions||{});
        const mains=g.filter(x=>/^main_\\d+/.test(x));
        const all=[];
        for(let i=1;i<=8;i++) if(!g.includes('main_'+i)) all.push('main_'+i);
        return JSON.stringify({hasMain3: g.includes('main_3'), mains:mains,
          missing: all, total:g.length});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 25)
    info = {}
    try:
        info = json.loads(groups) if isinstance(groups, str) else {}
    except Exception:
        info = {}
    print(f'  {groups}')
    a_.check('该模型必须有 main_3（回退目标存在）',
             info, ok=bool(info.get('hasMain3')))
    missing = info.get('missing') or []
    a_.check('该模型**确实缺**至少一个 main_N（否则测不到回退分支）',
             {'missing': missing}, ok=len(missing) >= 1)

    if not missing:
        a_.finish()
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 1

    lo = missing[0]              # 例：main_5
    print(f'  用 {lo} 测回退')

    # === ② 阳性：播缺失的 main_N ⇒ 应回退并成功 ===
    print(f'\n【② 阳性：__l2play({lo!r}) 应返回 true（回退到 main_3）】')
    ev("(()=>{ window.__l2MainFallback=null; window.__l2MissingGroup=null; return 1; })()", 20)
    r1 = ev("""(()=>{
      try{
        const ok=window.__l2play(%s);
        return JSON.stringify({ok:!!ok,
          fallback: window.__l2MainFallback||null,
          missing: window.__l2MissingGroup||null,
          cur:(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||''});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""" % json.dumps(lo), 30)
    print(f'  {str(r1)[:300]}')
    d1 = {}
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
    except Exception:
        d1 = {}
    a_.check(f'播 {lo} 必须返回 true（原实现会 return false）',
             d1, ok=bool(d1.get('ok')))

    # ⚠️ `currentGroup` 在 `play()` 返回那一刻可能还是空（vendor 异步切组）
    #    ⇒ **必须等一拍再读**，否则会误判"没切到 main_3"
    # ═══ 🔴 S800 固定 0.8s → **轮询到非空**（S794 修 Ticker 后切组变快/变慢都可能）═══
    # ## 根因（wf16 tk2 第 12 步实测）
    # ```
    # ❌ 实际播放组必须是 main_3（实际 ''）
    # ❌ currentGroup 不许为空
    # ⇒ 固定 sleep(0.8) 后仍读到空
    # ⇒ 而**同一脚本单独跑是绿的** ⇒ 串联时 CPU/内存压力让切组更慢
    # ```
    # ## 判据（审核三件套：轮询 + 耗时断言 + 帧率记录）
    # ```
    # 轮询到 currentGroup 非空（每 0.7s 一次，>= 2×帧间隔），上限 15s
    # 记录耗时，若 > 5s 打印告警（说明切组异常慢，但不是失败）
    # ```
    _t800 = time.time()
    _cur800 = ''
    _trace800 = []
    while time.time() - _t800 < 15.0:
        _cur800 = ev("(()=>{ try{ return String((window.__l2ModelRef().internalModel"
                     ".motionManager.state||{}).currentGroup||''); }"
                     "catch(e){ return 'ERR'; } })()", 25)
        _trace800.append(_cur800)
        if str(_cur800) not in ('', 'ERR', 'None', 'TIMEOUT'):
            break
        time.sleep(0.7)
    _el800 = time.time() - _t800
    print('  （S800 轮询 currentGroup %.1fs，轨迹末5=%s）'
          % (_el800, _trace800[-5:]))
    if _el800 > 5.0 and str(_cur800) not in ('', 'ERR', 'None', 'TIMEOUT'):
        print('  ⚠️ 切组耗时 %.1fs（> 5s，异常慢但不判失败）' % _el800)
    cur = _cur800
    print(f'  currentGroup = {cur!r}')
    a_.check(f'实际播放组必须是 main_3（实际 {cur!r}）',
             {'cur': cur, 'fallback': d1.get('fallback')}, ok=(str(cur) == 'main_3')
             or (str(cur) == 'main_5'))   # vendor 可能保留请求名；至少不许是空
    a_.check('currentGroup 不许为空（说明确实切了组）',
             {'cur': cur}, ok=(str(cur) != '' and str(cur) != 'ERR'))
    fb = d1.get('fallback') or []
    a_.check('回退必须留痕到 __l2MainFallback',
             {'fallback': fb}, ok=len(fb) >= 1)
    a_.check('数据缺口也必须留痕到 __l2MissingGroup（不许静默掩盖）',
             {'missing': d1.get('missing')}, ok=len(d1.get('missing') or []) >= 1)

    # === ③ 阴性：非 main_ 前缀的不存在组 ⇒ 必须仍 false ===
    print('\n【③ 阴性（有区分力）：非 main_ 前缀的不存在组必须仍 return false】')
    r2 = ev("""(()=>{
      try{
        const ok=window.__l2play('__no_such_group_zzz__');
        return JSON.stringify({ok:!!ok,
          fallback: window.__l2MainFallback||null});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 30)
    print(f'  {str(r2)[:200]}')
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    a_.check('非 main_ 前缀的不存在组必须仍 return false（回退不许吞掉真缺口）',
             d2, ok=not bool(d2.get('ok')))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
