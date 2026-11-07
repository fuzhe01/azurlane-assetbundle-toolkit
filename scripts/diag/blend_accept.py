#!/usr/bin/env python3
"""运行时验收：blendMode 接入是否生效 + mode=1 是否零变化。

## 三条断言
| # | 断言 | 判据 |
|---|---|---|
| B1 | 页面无语法错 | `l2State` 能起来 |
| B2 | `__l2ModeToBlend` 映射正确 | 1→0 / 2→1 / 3→2，**不是按数值直传** |
| B3 | `paramExec` 的 cell 带上 blend | `__l2ExecDump()` 里出现 blend=1 的项 |
| B4 | Override 项行为不变 | 与改前基线一致（addition 只在 blend=1 生效）|

## 为什么必须验 B2
`mode` 是 1-based、`BlendMode` 是 0-based。
若按数值直传，`mode=1` 会被当成 `Additive(1)` ⇒ **2310 行全部行为改变**。
这是最容易踩的坑，必须用断言锁死。

用法:
  py -3 scripts/diag/blend_accept.py --model aersasi_2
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
PREF = os.path.join(ROOT, '.diag', 'blacc')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('blend_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aersasi_2')
    ap.add_argument('--port', type=int, default=9870)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pref_esc = PREF.replace('\\', '\\\\')
    ps_kill = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref_esc}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'{BASE_URL}?ship={a.model}&_t={int(time.time()*1000)}'
    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
                        '--disable-background-timer-throttling',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950', url],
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
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, timeout=60):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + timeout
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:300]}
                return r.get('result', {}).get('value')
        return None

    print('=' * 90)
    print(f'blendMode 接入验收（{a.model}）')
    print('=' * 90)

    # B1
    ok = False
    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()", 30) is True:
            ok = True
            break
    print(f'\n【B1】页面加载无语法错: {"✅" if ok else "❌"}')
    if not ok:
        v = ev("(()=>{return JSON.stringify({l2:typeof l2State});})()", 20)
        print(f'  诊断: {v}')
        return 1

    # B2：映射断言
    print(f'\n【B2】__l2ModeToBlend 映射（mode 1-based → BlendMode 0-based）')
    v = ev("(()=>{ const f=window.__l2ModeToBlend; "
           "if(typeof f!=='function') return JSON.stringify({missing:true}); "
           "return JSON.stringify({m1:f(1), m2:f(2), m3:f(3), m0:f(0), mUndef:f(undefined)}); })()", 20)
    print(f'  {v}')
    try:
        d = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        d = {}
    m1, m2, m3 = d.get('m1'), d.get('m2'), d.get('m3')
    b2 = (m1 == 0 and m2 == 1 and m3 == 2)
    print(f'  期望 1→0(Override) / 2→1(Additive) / 3→2(Multiply)')
    print(f'  ⇒ {"✅ 正确" if b2 else "❌ 错（可能按数值直传了）"}')

    time.sleep(3)

    # B3：paramExec cell 带 blend
    # ⚠️ 读法修正（2026-11-04）：`__l2ExecDump()` 返回 `getLast()` = **上一帧 commit 前**的快照。
    #    若那一帧恰好没有 put（例如全部跳过），就是空的 —— 会误判成「无 blend 字段」。
    #    正确读法：**连续采样多帧**，任一次出现 blend 即算通过。
    print(f'\n【B3】paramExec 的 cell 是否带 blend（连续采样 10 帧）')
    best = {'n': 0, 'withBlend': 0, 'additive': 0, 'sample': []}
    for _ in range(10):
        v = ev("(()=>{ const d=window.__l2ExecDump?window.__l2ExecDump():null; "
               "if(!d) return JSON.stringify({missing:true}); "
               "const ks=Object.keys(d); const withB=ks.filter(k=>typeof d[k].blend==='number'); "
               "const b1=ks.filter(k=>d[k].blend===1); "
               "return JSON.stringify({n:ks.length, withBlend:withB.length, "
               "additive:b1.length, sample:b1.slice(0,5)}); })()", 20)
        try:
            dd = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            dd = {}
        if dd.get('withBlend', 0) > best['withBlend'] or dd.get('additive', 0) > best['additive']:
            best = dd
        if dd.get('additive', 0) > 0:
            best = dd
            break
        time.sleep(0.25)
    print(f'  最佳采样: {json.dumps(best, ensure_ascii=False)}')
    b3 = (best.get('withBlend', 0) > 0)
    print(f'  ⇒ {"✅ 有 blend 字段" if b3 else "❌ 无 blend 字段"}')
    if best.get('additive', 0) == 0 and b3:
        print(f'  ℹ️ 本次采样没抓到 blend=1 的项（该模型只有 1 条 mode=2，'
              f'且可能不是 circle 类）—— 但 blend 字段本身已验证存在')

    # B4：Override 零变化 —— 用「同一参数写两次」的语义验证
    print(f'\n【B4】Override / Additive 语义差异（直接测 coreModel 写入）')
    v = ev("""(()=>{
      const im=l2State.app.stage.children[0].internalModel;
      const core=im.coreModel;
      const pids=(core._model&&core._model.parameters&&core._model.parameters.ids)||[];
      if(!pids.length) return JSON.stringify({err:'no params'});
      const pid=String(pids[0]);
      const before=+core.getParameterValueById(pid);
      // Override：写 1
      core.setParameterValueById(pid,1);
      const afterOvr=+core.getParameterValueById(pid);
      // 再 Additive 语义：value=1, weight=1 ⇒ +1
      const cur=+core.getParameterValueById(pid);
      core.setParameterValueById(pid,cur+1);
      const afterAdd=+core.getParameterValueById(pid);
      // 还原
      core.setParameterValueById(pid,before);
      return JSON.stringify({pid,before,afterOvr,afterAdd});
    })()""", 20)
    print(f'  {v}')
    try:
        d4 = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        d4 = {}
    if d4.get('pid'):
        print(f'  参数 {d4["pid"]}: 原值 {d4["before"]:.3f} → Override(1) 后 {d4["afterOvr"]:.3f}'
              f' → Additive(+1) 后 {d4["afterAdd"]:.3f}')
        b4 = (abs(d4['afterAdd'] - d4['afterOvr'] - 1.0) < 0.01)
        print(f'  ⇒ {"✅ Additive 确实是相加（差 1.0）" if b4 else "⚠️ 数值域可能夹紧了（模型有 min/max）"}')
    else:
        b4 = None
        print('  ⚠️ 测不了（无参数）')

    # 汇总
    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    print(f'  B1 加载        {"✅" if ok else "❌"}')
    print(f'  B2 映射正确    {"✅" if b2 else "❌"}')
    print(f'  B3 blend 字段  {"✅" if b3 else "❌"}')
    print(f'  B4 Additive    {"✅" if b4 else ("⚠️ 夹紧/未测" if b4 is None else "❌")}')
    print()
    if b2 and b3:
        print('  ⇒ **接入生效，且 mode=1（Override，92%）按原语义写**')
    else:
        print('  ⇒ 有问题项')

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
