"""诊断：把等待拉长到 120s，每 15s 打印一次中间状态。"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
port = 19720
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d2_%d' % port)
os.makedirs(prof, exist_ok=True)
url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3&selftest=1'

proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1400,900', url],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
mid = [100]


def ev(expr):
    mid[0] += 1
    try:
        ws.settimeout(25)
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC:' + str(r['exceptionDetails'])[:100]
                return r.get('result', {}).get('value')
    except Exception as e:
        return 'CONN:%s' % type(e).__name__


try:
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=10) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    if gp:
        ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'],
                                         timeout=25, max_size=None)

    for k in range(9):
        time.sleep(15)
        t = (k + 1) * 15
        print('[t+%3ds]' % t, end='')
        if ws is None:
            print(' 无连接')
            continue
        pre = ev('String(!!document.getElementById("__selftest_out"))')
        ttl = ev('String(document.title).slice(0,60)')
        st = ev('String(window.__l2SelftestStarted)')
        err = ev('String(window.__l2SelftestErr||"-")')
        hud = ev('(function(){try{return String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))}catch(e){return "E"}})()')
        print(' pre=%-5s hud=%-5s started=%-5s err=%s' % (pre, hud, st, str(err)[:40]))
        if pre == 'true':
            body = ev('(function(){var e=document.getElementById("__selftest_out");return e?e.textContent.slice(0,300):""})()')
            print('     title:', str(ttl)[:80])
            print('     body :', str(body)[:280])
            break

finally:
    try:
        if ws:
            ws.close()
    except Exception:
        pass
    try:
        subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    try:
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % prof.replace('\\', '\\\\'))
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        pass
    shutil.rmtree(prof, ignore_errors=True)