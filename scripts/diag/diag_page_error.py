#!/usr/bin/env python3
"""诊断：页面跑到中途 `__l2ModelRef` 变成 not a function —— 抓控制台异常。"""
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
PREF = os.path.join(ROOT, '.diag', 'errprobe')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10214)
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
        print('✗ 连不上')
        return 2
    mid = [0]

    def call(method, params=None, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('method') in ('Runtime.exceptionThrown', 'Log.entryAdded',
                                   'Runtime.consoleAPICalled'):
                yield_ev = m
            if m.get('id') == mid[0]:
                return m.get('result', {})
        return None

    # 开启异常与日志监听
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.enable'}))
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Log.enable'}))
    time.sleep(0.5)

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('method') == 'Runtime.exceptionThrown':
                d = m['params']['exceptionDetails']
                print(f'  [异常] {d.get("text")} @{d.get("url","")}:{d.get("lineNumber")}')
                ex = d.get('exception') or {}
                if ex.get('description'):
                    print(f'    {str(ex["description"])[:300]}')
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                return r.get('result', {}).get('value')
        return None

    print('=' * 88)
    print('诊断：页面异常（重跑「切变体」路径）')
    print('=' * 88)

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>typeof window.__l2ModelRef==='function')()", 15) is True:
            break
    time.sleep(2.5)
    print('\n【起始】modelRef:', ev("(()=>typeof window.__l2ModelRef)()", 15))

    for pose in ('idle', 'idle9', 'idle', 'idle5'):
        ev("(()=>{ try{ window.__l2play('%s'); }catch(e){ return String(e); } return 1; })()" % pose, 20)
        time.sleep(1.3)
        print(f'  播 {pose:<8} modelRef={ev("(()=>typeof window.__l2ModelRef)()", 15)}'
              f'  wdv={ev("(()=>{try{return window.__l2WdvDbg()}catch(e){return String(e)}})()", 15)}')

    print('\n【末尾】modelRef:', ev("(()=>typeof window.__l2ModelRef)()", 15))
    print('  relErr:', ev("(()=>JSON.stringify(window.__l2RelErr||null))()", 15))
    print('  reactErr:', ev("(()=>JSON.stringify(window.__l2ReactErr||null))()", 15))
    print('  gyroErr:', ev("(()=>JSON.stringify(window.__l2GyroErr||null))()", 15))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
