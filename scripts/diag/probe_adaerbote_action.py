# S408 runtime probe: why does aderbote_3 / TouchIdle3 play touch_idle4?
# Derivation says action='touch_idle3' (verified in ship_l2d_map.json AND truth json),
# yet the product reported after='touch_idle4'. Need to see what the product actually
# reads at the moment of firing: am fields, gate state, and the selected group.
# NOTE: no triple-quotes inside this file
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'adaerbote_3'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_adaerbote_action'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    try:
        urllib.request.urlopen(URL, timeout=6)
    except Exception as e:
        print('FAIL: server unreachable (%s)' % e)
        return 3

    PREF = os.path.join(ROOT, '.diag', 'a408_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + MODEL
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10890', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10890/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL: cannot connect CDP')
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    print('[ready] ok=%s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    print('')
    print('=' * 74)
    print('S408 aderbote_3 / TouchIdle3 runtime probe')
    print('=' * 74)

    print('\n[1] actionFor(TouchIdle3) - what the product reads')
    print(' ', ev("(()=>{try{var f=window.__l2ActionFor;"
           "if(typeof f!=='function') return 'no-export';"
           "var r=f('TouchIdle3');return JSON.stringify(r);}catch(e){return 'ERR';}})()", 30))

    print('\n[2] baseline currentGroup before firing')
    print(' ', ev("(()=>{try{var m=window.__l2ModelRef();"
           "var mm=m.internalModel.motionManager;var s=mm.state||{};"
           "return JSON.stringify({cur:String(s.currentGroup||''),"
           "prio:s.currentPriority});}catch(e){return 'ERR';}})()", 25))

    print('\n[3] fire TouchIdle3 and read the returned am + after state')
    print(' ', ev("(()=>{try{var f=window.__l2FireTrigger;"
           "if(typeof f!=='function') return 'no-export';"
           "var r=f('TouchIdle3');return String(r);}catch(e){return 'ERR';}})()", 30))
    time.sleep(1.5)
    print('  after:')
    print(' ', ev("(()=>{try{var m=window.__l2ModelRef();"
           "var mm=m.internalModel.motionManager;var s=mm.state||{};"
           "return JSON.stringify({cur:String(s.currentGroup||''),prio:s.currentPriority});}"
           "catch(e){return 'ERR';}})()", 25))

    print('\n[4] fireDbg (product-side diagnostic of the last trigger)')
    print(' ', ev("(()=>{try{return JSON.stringify(window.__l2FireDbg||{});}catch(e){return 'ERR';}})()", 25))

    print('\n[5] the select element value (which group the UI thinks is playing)')
    print(' ', ev("(()=>{try{var s=document.getElementById('l2Motion');"
           "return JSON.stringify({val:String(s&&s.value||''),"
           "n:s?s.options.length:0});}catch(e){return 'ERR';}})()", 25))

    print('\n[6] does the model have touch_idle4 at all?')
    print(' ', ev("(()=>{try{var f=window.__l2ActionFor;"
           "return JSON.stringify({t4: f?f('TouchIdle4'):'no',"
           "t3: f?f('TouchIdle3'):'no'});}catch(e){return 'ERR';}})()", 30))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())