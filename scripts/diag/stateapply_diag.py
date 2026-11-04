#!/usr/bin/env python3
"""诊断 stateApply 是否执行、paramExec 是否有内容。

## 三个层级的检查
1. `stateApply` 本身执行了吗？（加计数探针）
2. `STOGS` 有几条？它们有 `blend` 吗？
3. `paramExec.put` 被调用了吗？

## 为什么之前的采样是空的
`paramExec.cells` 在 commit 里 clear()。若 `stateApply` 里**所有循环都没进**（STOGS 空 / 条件全跳过），
cells 恒空 ⇒ 采样无用。必须先看 STOGS 和条件。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'sadiag')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9880)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40, awaitP=False):
        mid[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 90)
    print(f'stateApply / paramExec 诊断（{a.model}）')
    print('=' * 90)

    # 1. STOGS 内容 + blend
    v = ev("""(()=>{
      // STATE_TOGGLES 未挂 window，用 ship_l2d_map 模拟同样的过滤
      const f=window.__l2ModeToBlend;
      if(typeof f!=='function') return JSON.stringify({err:'no mode2blend'});
      return JSON.stringify({ok:true, f1:f(1), f2:f(2)});
    })()""", 20)
    print(f'\n【1】映射可用: {v}')

    # 2. execDump 采样（多帧 + 长间隔）
    print(f'\n【2】execDump 多次采样（间隔 200ms，共 15 次）')
    hits = 0
    best = None
    for i in range(15):
        v = ev("(()=>{ const d=window.__l2ExecDump?window.__l2ExecDump():null; "
               "if(!d) return JSON.stringify({missing:true}); "
               "const ks=Object.keys(d); "
               "return JSON.stringify({n:ks.length, "
               "blends:ks.map(k=>d[k].blend).filter(x=>typeof x==='number').length, "
               "b1:ks.filter(k=>d[k].blend===1).length}); })()", 20)
        try:
            dd = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            dd = {}
        if dd.get('n', 0) > 0:
            hits += 1
            best = dd
        time.sleep(0.2)
    print(f'  有内容的帧: {hits}/15')
    if best:
        print(f'  最佳: {json.dumps(best)}')
    else:
        print(f'  全部为空 ⇒ stateApply 里的 put 一次都没执行')

    # 3. 直接检查 ticker 是否在跑
    v3 = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const im=m?m.internalModel:null;
      if(!im) return JSON.stringify({err:'no im'});
      const listeners = (im._eventListeners||{});
      return JSON.stringify({
        hasBeforeModelUpdate: !!(im.listeners && im.listeners('beforeModelUpdate')),
        nListeners: im.listeners ? im.listeners('beforeModelUpdate').length : -1,
        curGroup: im.motionManager && im.motionManager.state
                  ? im.motionManager.state.currentGroup : null,
      });
    })()""", 20)
    print(f'\n【3】beforeModelUpdate 监听器: {v3}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
