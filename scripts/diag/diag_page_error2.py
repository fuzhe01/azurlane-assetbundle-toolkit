#!/usr/bin/env python3
"""最小诊断：直接订阅 CDP 的 Runtime.exceptionThrown，抓页面**加载期**异常。

## 为什么上一版没抓到
`call()` 里 `yield_ev = m` 是死代码（没 print 也没 yield），
且 `Runtime.enable` 之后的第一批事件在 `time.sleep` 期间到达却没人读。
⇒ 改成「先 enable，再把所有事件持续读到 buffer 里，最后统一打印」。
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
PREF = os.path.join(ROOT, '.diag', 'errprobe2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10216)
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

    # ⚠️ 先起一个空白页，enable 之后再导航 —— 这样才能抓到**加载期**异常
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        'about:blank'],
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

    def drain(seconds):
        """持续读 socket，把事件塞进 events，把命令回复丢掉"""
        end = time.time() + seconds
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
    send('Debugger.enable')
    drain(0.6)

    print('=' * 88)
    print('抓加载期异常（先 enable 再导航）')
    print('=' * 88)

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
            errs.append((d.get('lineNumber'), d.get('url', ''),
                         str(ex.get('description') or d.get('text') or '')[:400]))
        elif m.get('method') == 'Log.entryAdded':
            e = m['params']['entry']
            if e.get('level') in ('error', 'warning'):
                errs.append((e.get('lineNumber'),
                             e.get('url', ''),
                             f'[{e.get("level")}] {str(e.get("text"))[:400]}'))

    if not errs:
        print('  ✅ 未捕获异常（页面可能正常，只是探针名不对）')
    else:
        print(f'  ✗ {len(errs)} 条异常/错误：')
        for ln, u, txt in errs[:12]:
            print(f'\n  · 行 {ln}  {u}')
            print(f'    {txt[:300]}')

    # 顺便报探针存活
    send('Runtime.evaluate', {'expression': "JSON.stringify({"
        "mref:typeof window.__l2ModelRef,wdv:typeof window.__l2WdvDbg,"
        "play:typeof window.__l2play,irq:typeof window.__l2IgnoreReactAgg})",
        'returnByValue': True})
    drain(4.0)
    for m in events[::-1]:
        if m.get('method') == 'Runtime.evaluate':
            pass
    # 直接用新命令读
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': "JSON.stringify({"
                            "mref:typeof window.__l2ModelRef,wdv:typeof window.__l2WdvDbg,"
                            "play:typeof window.__l2play,irq:typeof window.__l2IgnoreReactAgg})",
                            'returnByValue': True}}))
    drain(4.0)
    print('\n  探针存活: 见下')
    for m in events[::-1]:
        r = m.get('result') or {}
        v = (r.get('result') or {}).get('value')
        if isinstance(v, str) and 'mref' in v:
            print('   ', v)
            break

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
