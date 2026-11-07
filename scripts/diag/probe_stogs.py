# S411 probe: what triggers/ids does __stateTogglesInfo actually expose for the spec models?
# Needed because casefold did not resolve touchdrag6/7, so the table may use a different
# naming scheme entirely for those rows.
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
    if probe_guard and not probe_guard.acquire('probe_stogs'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    # 取规格里涉及的两个模型
    sp = json.load(open(os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json'),
                        encoding='utf-8'))
    targets = {}
    for s in sp.get('specs', []):
        if s.get('id') in ('B-CMAP-003', 'B-CMAP-006'):
            targets[s['id']] = s.get('model')
    print('targets: %s' % targets)

    for rid, model in targets.items():
        if not model:
            continue
        PREF = os.path.join(ROOT, '.diag', 's411_%d_%d' % (int(time.time()), os.getpid()))
        os.makedirs(PREF, exist_ok=True)
        pe = PREF.replace('\\', '\\\\')
        kill = ("$ErrorActionPreference='SilentlyContinue';"
                "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                "Where-Object { $_.CommandLine -like '*%s*' } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=0x08000000)
        time.sleep(1)

        u = URL + '?ship=' + model
        chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                            '--remote-debugging-port=10891', '--remote-allow-origins=*',
                            '--user-data-dir=%s' % PREF, '--no-first-run',
                            '--no-default-browser-check',
                            '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                            '--window-size=1400,1000',
                            '--disable-background-timer-throttling', u],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ws = None
        for _ in range(90):
            try:
                tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10891/json'))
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
            continue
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
        if not ok:
            print('FAIL: ready')
            ws.close()
            continue
        for _ in range(70):
            time.sleep(0.8)
            if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
                  "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
                break
        time.sleep(3.0)

        print('\n' + '=' * 70)
        print('%s  model=%s' % (rid, model))
        print('=' * 70)
        r = ev("(()=>{try{var f=window.__stateTogglesInfo;"
               "if(typeof f!=='function') return 'no-export';"
               "var o=f();return JSON.stringify(o);}catch(e){return 'ERR';}})()", 40)
        d = {}
        if isinstance(r, str) and r.startswith('['):
            try:
                d = json.loads(r)
            except Exception:
                d = {}
        elif isinstance(r, str) and r.startswith('{'):
            try:
                d = json.loads(r)
            except Exception:
                d = {}
        if isinstance(d, dict):
            rows = d.get('rows') or d.get('toggles') or []
        else:
            rows = d
        print('  装扮项数: %d' % (len(rows) if hasattr(rows, '__len__') else -1))
        if isinstance(rows, list):
            for o in rows[:20]:
                if isinstance(o, dict):
                    print('    trigger=%-16r id=%-16r kind=%r'
                          % (o.get('trigger'), o.get('id'), o.get('kind')))
        else:
            print('  raw: %s' % str(r)[:300])

        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=0x08000000)
        time.sleep(1)

    return 0


if __name__ == '__main__':
    sys.exit(main())