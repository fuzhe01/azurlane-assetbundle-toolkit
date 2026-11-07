# S434 diagnose why __CURVE_NATURE never becomes ready despite two warm hooks.
# Checks: (1) is __l2WarmCurves defined? (2) has it run (Done flag)? (3) did the fetch
# even start / fail? (4) what does __CURVE_NATURE getter return?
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
MODEL = 'ougen_8'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_curve_nature'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's434_%d_%d' % (int(time.time()), os.getpid()))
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
                        '--remote-debugging-port=10896', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10896/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL: CDP')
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
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(90):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4.0)

    print('')
    print('=' * 72)
    print('S434 __CURVE_NATURE readiness diagnosis')
    print('=' * 72)

    print('\n[1] is the hook defined? has it run?')
    print(' ', ev("(()=>{try{return JSON.stringify({"
           "defined:typeof window.__l2WarmCurves==='function',"
           "done:window.__l2WarmCurvesDone||0,"
           "curveNatureExport:!!window.__CURVE_NATURE,"
           "motionCurvesExport:!!window.__MOTION_CURVES});}catch(e){return 'ERR';}})()", 30))

    print('\n[2] what does __CURVE_NATURE hold?')
    print(' ', ev("(()=>{try{var c=window.__CURVE_NATURE;"
           "if(!c) return JSON.stringify({absent:true});"
           "return JSON.stringify({keys:Object.keys(c).slice(0,5),"
           "models:c.models?Object.keys(c.models).length:null});"
           "}catch(e){return 'ERR';}})()", 30))

    print('\n[3] what does __MOTION_CURVES hold?')
    print(' ', ev("(()=>{try{var m=window.__MOTION_CURVES;"
           "if(!m) return JSON.stringify({absent:true});"
           "return JSON.stringify({models:Object.keys(m).length,"
           "sample:Object.keys(m).slice(0,3)});}catch(e){return 'ERR';}})()", 30))

    print('\n[4] did the fetch happen / what status?')
    print(' ', ev("(()=>{try{var rs=performance.getEntriesByType('resource');"
           "var f=rs.filter(function(e){return e.name.indexOf('curve_nature')>=0;});"
           "return JSON.stringify({n:f.length,"
           "items:f.map(function(e){return {ms:Math.round(e.duration),"
           "kb:Math.round((e.transferSize||0)/1024),st:e.responseStatus};})});"
           "}catch(e){return 'ERR';}})()", 30))

    print('\n[5] force call the hook now and re-check after 8s')
    print(' ', ev("(()=>{try{if(window.__l2WarmCurves){window.__l2WarmCurves();"
           "return 'called';}return 'no-hook';}catch(e){return 'ERR:'+e;}})()", 30))
    for i in range(4):
        time.sleep(2)
        r = ev("(()=>{try{var c=window.__CURVE_NATURE;"
               "return JSON.stringify({models:c&&c.models?Object.keys(c.models).length:null});}"
               "catch(e){return 'ERR';}})()", 25)
        print('   +%ds: %s' % ((i + 1) * 2, r))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())