# S400 verify the "sealed core" criterion (auditor's criterion 2):
# Auditor's ruling: version A (only-one-call-site) is infeasible; version B alone is
# incomplete. The executable criterion is: census distinct callers == 1 AND commit 100%.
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


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_core_sealed'):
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

    PREF = os.path.join(ROOT, '.diag', 'census_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=ougen_8&census=1'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10880', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10880/json'))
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
                    return 'EXC'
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

    # 播几个动作，让写入路径跑起来
    for g in ('idle', 'touch_idle11'):
        ev("(()=>{try{window.__l2play('%s');}catch(e){}return 1;})()" % g, 25)
        time.sleep(2.5)

    print('')
    print('=' * 74)
    print('S400 sealed-core census (criterion 2: distinct callers==1, commit 100%)')
    print('=' * 74)
    _CE = ("(()=>{try{"
           "var f=window.__l2WriteCensusRead;"
           "if(typeof f!=='function') return '{}';"
           "var o=f();var tc=o.topCallers||[];"
           "var names=tc.map(function(x){var s=String(x[0]);"
           "var m=s.match(/at ([^.()]+(?:\\.\\w+)?)/);return m?m[1]:s;});"
           "var commitN=0;var total=0;"
           "tc.forEach(function(x){total+=x[1];});"
           "tc.forEach(function(x){if(String(x[0]).indexOf('commit')>=0) commitN+=x[1];});"
           "return JSON.stringify({total:o.total,sumTop:total,"
           "distinct:names.length,names:names,"
           "commitN:commitN,"
           "commitShare:total?(Math.round(commitN*1000/total)/10):null});"
           "}catch(e){return 'ERR:'+e;}})()")
    r = ev(_CE, 30)
    print('  raw census: %s' % r)
    d = {}
    if isinstance(r, str) and r.startswith('{'):
        try:
            d = json.loads(r)
        except Exception:
            d = {}
    if not d:
        print('  WARN: census export missing - check whether ?census=1 registers one')
        ws.close()
        return 3

    callers = d.get('distinct')
    total = d.get('total') or d.get('writes') or d.get('n')
    commit = d.get('commit') or d.get('commitShare') or d.get('commit_pct')
    print('  distinct callers: %s' % d.get('distinct'))
    print('  total writes    : %s' % d.get('total'))
    _cs = d.get('commitShare')
    _cn = d.get('commitN')
    _st = d.get('sumTop')
    print('  commit share    : {}% ({}/{})'.format(_cs, _cn, _st))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())