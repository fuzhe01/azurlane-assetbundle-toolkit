# S418d clean rewrite of the NO_ITEM probe.
# Key finding so far: aerbien_3 DOES list touchdrag7 -> touch_drag7 in __stateTogglesInfo,
# but __l2CostumeById('touch_drag7') returns NO_ITEM. Need the parameter read + toggle ret.
# Implementation note: build every JS expression as ONE plain string; never mix
# implicit concatenation with % formatting (that bit me three times).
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

# 单引号常量，避免嵌套引号
Q1 = '"'


def js_read(pid):
    return ('(()=>{try{var c=window.__l2CoreRef();'
            'var ix=c.getParameterIndex(' + Q1 + pid + Q1 + ');'
            'var raw=c._model.parameters.values;'
            'return JSON.stringify({ix:ix,v:ix>=0?+raw[ix].toFixed(4):null});'
            '}catch(e){return "ERR";}})()')


def js_costume(pid):
    return ('(()=>{try{var f=window.__l2CostumeById;'
            'if(typeof f!=="function") return "no-export";'
            'var r=f(' + Q1 + pid + Q1 + ');'
            'return JSON.stringify(r);'
            '}catch(e){return "ERR:"+e;}})()')


def js_stogs():
    return ('(()=>{try{var f=window.__stateTogglesInfo;'
            'if(typeof f!=="function") return "no-export";'
            'var o=f()||[];'
            'return JSON.stringify(o.map(function(t){return {trigger:t.trigger,id:t.id};}));'
            '}catch(e){return "ERR";}})()')


def js_model():
    return ('(()=>{try{var f=window.__l2ModelRef;'
            'if(typeof f!=="function") return "no-export";'
            'var m=f();'
            'return JSON.stringify({has:!!m,'
            'name:String((m&&m.internalModel&&m.internalModel.settings&&'
            'm.internalModel.settings.name)||"")});'
            '}catch(e){return "ERR";}})()')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_noitem2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's418d_%d_%d' % (int(time.time()), os.getpid()))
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
                        '--remote-debugging-port=10895', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10895/json'))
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
    print('S418d aerbien_3 / %s : NO_ITEM diagnosis' % PID)
    print('=' * 72)
    print('\n[1] costume table')
    print(' ', ev(js_stogs(), 40))
    print('\n[2] model identity')
    print(' ', ev(js_model(), 25))
    print('\n[3] param BEFORE')
    print(' ', ev(js_read(PID), 25))
    print('\n[4] __l2CostumeById(%s)' % PID)
    print(' ', ev(js_costume(PID), 30))
    time.sleep(1.5)
    print('\n[5] param AFTER')
    print(' ', ev(js_read(PID), 25)

          )
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())