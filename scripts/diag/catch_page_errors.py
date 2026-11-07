#!/usr/bin/env python3
"""用 CDP 的 Log + Runtime.exceptionThrown 抓页面真实错误。"""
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
PREF = os.path.join(ROOT, '.diag', 'catch')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('catch_page_errors'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aersasi_2')
    ap.add_argument('--port', type=int, default=9874)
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

    # 开启日志域
    for method in ('Runtime.enable', 'Log.enable'):
        mid = 1
        ws.send(json.dumps({'id': mid, 'method': method}))

    msgs = []
    ws.settimeout(1.0)
    t0 = time.time()
    while time.time() - t0 < 20:
        try:
            m = json.loads(ws.recv())
        except Exception:
            continue
        meth = m.get('method')
        if meth == 'Runtime.exceptionThrown':
            d = m.get('params', {}).get('exceptionDetails', {})
            msgs.append(('EXC', d.get('text'), d.get('exception', {}).get('description'),
                         d.get('lineNumber'), d.get('url')))
        elif meth == 'Log.entryAdded':
            e = m.get('params', {}).get('entry', {})
            msgs.append(('LOG', e.get('level'), e.get('text'), e.get('lineNumber'), e.get('url')))
        elif meth == 'Runtime.consoleAPICalled':
            p = m.get('params', {})
            args = ' '.join(str(x.get('value','')) for x in (p.get('args') or [])[:3])
            if p.get('type') in ('error','warning'):
                msgs.append((p.get('type','').upper(), args, '', 0, ''))

    print('=' * 90)
    print(f'页面错误捕获（{a.model}）')
    print('=' * 90)
    if not msgs:
        print('\n  未捕获到错误/警告')
    for kind, *rest in msgs[:20]:
        print(f'\n▌{kind}')
        for x in rest:
            if x: print(f'   {str(x)[:200]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
