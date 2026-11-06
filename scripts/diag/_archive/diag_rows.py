#!/usr/bin/env python3
"""诊断 `__l2Rows()` 为何返回空数组（改动后回归）。"""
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
PREF = os.path.join(ROOT, '.diag', 'rowsdbg')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10266)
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

    def ev(expr, t=90, quiet=False):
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
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 80)
    print('诊断 __l2Rows()')
    print('=' * 80)
    print(f'  typeof: {ev("(()=>typeof window.__l2Rows)()", 20)}')
    print(f'  返回值: {str(ev("(()=>{try{const v=window.__l2Rows(); return JSON.stringify({t:typeof v, len:(v&&v.length), isArr:Array.isArray(v)});}catch(e){return \"EXC:\"+e;}})()", 30))[:300]}')

    # 直接查内部变量是否可用（通过一个已知能读的出口）
    print(f'\n  __l2StateData: {str(ev("(()=>{try{return JSON.stringify(window.__l2StateData());}catch(e){return \"EXC:\"+e;}})()", 30))[:200]}')
    print(f'  __l2RelFix:    {ev("(()=>typeof window.__l2RelFix)()", 20)}')
    print(f'  __l2SmoothDbg: {ev("(()=>typeof window.__l2SmoothDbg)()", 20)}')
    print(f'  __l2ListenerApply: {ev("(()=>typeof window.__l2ListenerApply)()", 20)}')

    # 抓页面自身异常
    print('\n  页面错误收集:')
    for k in ('__l2RelErr', '__l2ReactErr', '__l2PersistErr', '__l2GyroErr'):
        v = ev("(()=>{try{return JSON.stringify(window.%s||null);}catch(e){return null;}})()" % k, 20)
        if v and v != 'null':
            print(f'    {k} = {str(v)[:200]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
