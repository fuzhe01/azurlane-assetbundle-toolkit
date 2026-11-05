#!/usr/bin/env python3
"""实测：`loadData` 的 relClearAll 那行是否真的中断了读回循环。

## 判据（三条，直击审计的判断）
```
① 在页面里注入一个「触发 loadData 的 `else` 分支」的场景（存档 == start_value）
   ⇒ 若该行抛 TDZ，则 `_cleared` 永远不会增，且**它之后的循环体全部没执行**
② 用 `__l2PersistApplied` / `__l2PersistPending` 观察：若它们在真实存档下大于 0，
   说明循环能跑到（该行**没有**中断它）—— 那审计判断要修正
③ 直接看页面有没有 `ReferenceError: Cannot access 'relClearAll' before initialization`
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'tdzprobe')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    ap.add_argument('--port', type=int, default=10320)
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

    # 先起空白页，enable 之后再导航 —— 才能抓到加载期异常
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', 'about:blank'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs if x.get('webSocketDebuggerUrl')]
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
    events = []

    def send(method, params=None):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
        return mid[0]

    def drain(sec):
        end = time.time() + sec
        ws.settimeout(0.4)
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                continue
            if 'method' in m:
                events.append(m)

    send('Runtime.enable')
    send('Log.enable')
    drain(0.6)

    print('=' * 90)
    print('实测 loadData 的 relClearAll TDZ 效应')
    print('=' * 90)

    url = (f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
           f'?ship={a.model}&_t={int(time.time()*1000)}')
    send('Page.enable')
    send('Page.navigate', {'url': url})
    drain(14.0)

    errs = []
    for m in events:
        if m.get('method') == 'Runtime.exceptionThrown':
            d = m['params']['exceptionDetails']
            ex = d.get('exception') or {}
            errs.append(str(ex.get('description') or d.get('text') or '')[:300])
        elif m.get('method') == 'Log.entryAdded':
            e = m['params']['entry']
            if e.get('level') == 'error':
                errs.append(str(e.get('text'))[:300])

    print('\n【① 页面异常（找 TDZ / ReferenceError）】')
    tdz = [e for e in errs if 'before initialization' in e or 'ReferenceError' in e]
    if tdz:
        print(f'  ✗ 抓到 TDZ 类异常 {len(tdz)} 条:')
        for e in tdz[:4]:
            print(f'    {e[:220]}')
    else:
        print('  ✅ 未抓到 TDZ/ReferenceError 异常')
    if errs:
        print(f'  （全部异常 {len(errs)} 条，前 4 条）:')
        for e in errs[:4]:
            print(f'    {e[:200]}')

    print('\n【② 读回计数（若循环被中断，它们会是 0）】')
    send('Runtime.evaluate', {'expression': """JSON.stringify({
        applied: (window.__l2PersistApplied? window.__l2PersistApplied():null),
        pending: (window.__l2PersistPending? window.__l2PersistPending():null),
        done: window.__l2PendingDone||0,
        loadStep: window.__l2LoadStep===true,
        dragKeys:(()=>{let n=0;try{for(let i=0;i<localStorage.length;i++){
          if(String(localStorage.key(i)).indexOf('l2d_drag_')===0)n++;}}catch(e){}return n;})()
      })""", 'returnByValue': True})
    drain(4.0)
    for m in reversed(events):
        r = (m.get('result') or {})
        v = (r.get('result') or {}).get('value')
        if isinstance(v, str) and 'applied' in v:
            print(f'  {v}')
            break

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 若 ① 抓到 `Cannot access 'relClearAll' before initialization`
    ⇒ 审计判断成立，`loadData` 的读回循环在那行之后**全部中断**
  · 若 ② 的 applied/pending 仍 > 0（在有存档的情况下）
    ⇒ 说明循环实际能跑到，需进一步分清是"该行没抛"还是"抛了但循环已走完"''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
