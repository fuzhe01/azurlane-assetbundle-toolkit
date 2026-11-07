#!/usr/bin/env python3
"""§325c 极简探针：只读三件事，绝不打印大 JSON。

## 要回答
```
① `motionManager.definitions` 里到底有几个 `main_*`？（用 window.__l2ModelRef 现取，不依赖闭包）
② `motionManager.groups` 的 keys 里有没有 main_*？
③ `__l2IdleAutoDiag().pool` 是多少？
```
⚠️ 输出必须短：只打印计数与**前 12 个** key，不打印整份数据。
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_main_pool_min'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10640)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 'mini')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling',
                        f'{url}?ship={a.model}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=120):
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
                    return '__EXC:' + str(det.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return None

    ok, secs, last = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] ok={ok} {secs}s')
    if not ok:
        print(f'  ✗ 未就绪 last={last}')
        ws.close()
        return 2
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    print('=' * 88)
    print('§325c 极简：main_* 到底在不在 definitions / groups 里')
    print('=' * 88)

    # ① definitions 的 main_* 计数（用现取，不依赖闭包）
    r1 = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const mm2=m.internalModel.motionManager;
        const dk=Object.keys(mm2.definitions||{});
        const mains=dk.filter(k=>/^main_\\d+$/.test(k));
        return JSON.stringify({nDefs:dk.length, nMain:mains.length, mains:mains.slice(0,12)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'\n① definitions: {r1}')

    # ② groups 的 keys
    r2 = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const mm2=m.internalModel.motionManager;
        const g=mm2.groups;
        const gk=Array.isArray(g)? g.map(String) : Object.keys(g||{});
        const gm=gk.filter(k=>/^main_\\d+$/.test(k));
        return JSON.stringify({nGroups:gk.length, nMainInGroups:gm.length,
                               mains:gm.slice(0,12), sample:gk.slice(0,10)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'\n② groups: {r2}')

    # ③ 闭包版 pool
    r3 = ev("(()=>{ try{ const d=window.__l2IdleAutoDiag?window.__l2IdleAutoDiag():null;"
            "return JSON.stringify(d?{pool:d.pool,cur:d.cur,err:d.err,fired:d.fired}:'(无出口)'); }"
            "catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'\n③ __l2IdleAutoDiag: {r3}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  若 ① 有 main_* 而 ③ pool 空
     ⇒ 闭包版 mainIdleGroups 的 `groups` 不是 definitions 的 keys
     ⇒ 修法：mainIdleGroups 改用 window.__l2ModelRef().internalModel.motionManager.definitions

  若 ① 也 0 个 main_*
     ⇒ ougen_8 数据层没有 main_* 组 ⇒ 30s 自动播在本模型不适用（换模型验证）

  若 ② nMainInGroups > 0 但 ③ 空
     ⇒ groups 结构读法不对（可能是 Map 而非对象）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())