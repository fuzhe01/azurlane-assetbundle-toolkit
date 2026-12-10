"""诊断：为什么 ?selftest=1 没触发自检。"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
port = 19700
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_diagq_%d' % port)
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

try:
    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                break
        except Exception:
            pass

    time.sleep(8)
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    if not gp:
        print('无 target')
        sys.exit(1)

    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=20, max_size=None)

    def ev(expr, i):
        ws.send(json.dumps({'id': i, 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == i:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC: ' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')

    print('=== 触发条件诊断 ===')
    print('  location.search      :', ev('location.search', 1))
    print('  location.href        :', str(ev('location.href', 2))[:100])
    print('  _qs("selftest")      :',
          ev("(function(){var m=location.search.match(new RegExp('[?&]selftest=([^&]*)'));"
             "return m?decodeURIComponent(m[1]):'NOT-FOUND'})()", 3))
    print()
    print('=== 脚本是否加载 ===')
    print('  __l2SelftestStarted  :', ev('String(window.__l2SelftestStarted)', 4))
    print('  <pre> 存在           :', ev('String(!!document.getElementById("__selftest_out"))', 5))
    print('  document.title       :', str(ev('document.title', 6))[:100])
    print()
    print('=== 脚本标签 ===')
    print(ev("(function(){var s=document.querySelectorAll('script[src]');"
             "var r=[];for(var i=0;i<s.length;i++){if(s[i].src.indexOf('selftest')>=0)r.push(s[i].src)}"
             "return JSON.stringify(r)})()", 7))
    print()
    print('=== 是否有 JS 错误 ===')
    print('  window.__l2SelftestErr:', ev('String(window.__l2SelftestErr||"(none)")', 8))

    ws.close()
finally:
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
    import shutil
    shutil.rmtree(prof, ignore_errors=True)