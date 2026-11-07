# S418 probe __l2CostumeById('touch_drag7') on aerbien_3 to see why it returns NO_ITEM
# even though __stateTogglesInfo lists touchdrag7 -> touch_drag7.
# Hypothesis: __l2CostumeById looks up by `id`, but STOGS stores the costume id in a
# different field, or it requires a preceding state (own / _costumeOwned).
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
MODEL = 'aerbien_3'
PID = 'touch_drag7'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_costume_by_id'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's418_%d_%d' % (int(time.time()), os.getpid()))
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
                        '--remote-debugging-port=10894', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10894/json'))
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
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    print('')
    print('=' * 72)
    print('S418 aerbien_3 / %s : why NO_ITEM ?' % PID)
    print('=' * 72)

    print('\n[1] costume table entries (trigger vs id)')
    print(' ', ev("(()=>{try{var f=window.__stateTogglesInfo;"
           "var o=f?f():null;if(!o) return 'no-export';"
           "return JSON.stringify(o.map(function(t){return {trigger:t.trigger,"
           "id:t.id,kind:t.kind,own:t._costumeOwned};}));}catch(e){return 'ERR';}})()", 40))

    print('\n[2] parameter value BEFORE')
    print(' ', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var ix=c.getParameterIndex('%s');var raw=c._model.parameters.values;"
           "return JSON.stringify({ix:ix,v:ix>=0?+raw[ix].toFixed(4):null});}"
           "catch(e){return 'ERR';})()" % PID, 25))

    print('\n[3] call __l2CostumeById(%r)' % PID)
    print(' ', ev("(()=>{try{var f=window.__l2CostumeById;"
           "if(typeof f!=='function') return 'no-export';"
           "var r=f('%s');return JSON.stringify(r);}catch(e){return 'ERR';})()" % PID, 30))
    time.sleep(1.5)

    print('\n[4] parameter value AFTER')
    print(' ', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var ix=c.getParameterIndex('%s');var raw=c._model.parameters.values;"
           "return JSON.stringify({ix:ix,v:ix>=0?+raw[ix].toFixed(4):null});}"
           "catch(e){return 'ERR';})()" % PID, 25))

    print('\n[5] is the current model really aerbien_3 ?')
    print(' ', ev("(()=>{try{var f=window.__l2ModelRef();"
           "return JSON.stringify({key:window.GALLERY&&window.GALLERY.curSkin"
           "||String((document.getElementById('selSkin')||{}).value||'')});}"
           "catch(e){return 'ERR';}})()", 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())