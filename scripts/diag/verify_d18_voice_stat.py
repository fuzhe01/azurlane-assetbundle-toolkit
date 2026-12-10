"""统计版 D18 语音判据（audit-d18-voice 指定）：每 case 重复 N 次统计分布。

## 审核结论
「阳性/29 同分布 True、30 恒 False」才是有区分力的判据；
单次采样会因 audio 异步时序抖动，不应追求单次全过。
本脚本每 case 跑 5 次，统计 True 次数。
"""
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
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'
port = 23800
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d18stat_%d' % port)
os.makedirs(prof, exist_ok=True)
url = '%s?ship=aerbien_3&_t=%d' % (BASE, int(time.time()))

proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1600,1000', url],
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
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
    mid = [10]

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC:' + str(r['exceptionDetails'].get('exception', {}).get('description', ''))[:120]
                return r.get('result', {}).get('value')

    def cmd(method, params):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m

    try:
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        pt = ev("""(function(){
          var el=document.getElementById('imgStage')||document.querySelector('img');
          if(!el) return 'no-el';
          var r=el.getBoundingClientRect();
          return JSON.stringify({x:Math.round(r.left+r.width/2),
                                 y:Math.round(r.top+r.height/2),
                                 w:r.width, right:r.right});
        })()""")
        try:
            p = json.loads(pt)
        except Exception:
            p = {}
        if 'x' not in p:
            print('落点失败:', str(pt)[:100])
            sys.exit(1)
        x0, y0 = p['x'], p['y']
        print('落点: x=%s y=%s right=%s' % (x0, y0, p.get('right')))

        def one(dx, dy, held):
            ev("(function(){try{if(window.__l2HideSub)window.__l2HideSub();}catch(e){}})()")
            time.sleep(0.12)
            cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
                'x': x0, 'y': y0, 'button': 'left', 'clickCount': 1})
            time.sleep(held / 1000.0)
            cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                'x': x0 + dx, 'y': y0 + dy, 'button': 'left', 'clickCount': 1})
            for _w in range(30):  # 1500ms
                time.sleep(0.05)
                sub = ev("(function(){var e=document.getElementById('mSub');"
                         "return (e&&e.classList.contains('on'))?e.textContent:''})()")
                if sub and str(sub).strip():
                    return True
            return False

        N = 5
        cases = [('阳性', 0, 0, 100), ('边界29', 29, 0, 100),
                 ('边界30', 30, 0, 100), ('超时', 0, 0, 600)]
        print()
        print('=== 统计版判据（每 case %d 次）===' % N)
        dist = {}
        for name, dx, dy, held in cases:
            yes = sum(1 for _ in range(N) if one(dx, dy, held))
            dist[name] = yes
            print('  %-8s True %d/%d' % (name, yes, N))

        # 判据：阳性/29 同分布（都 >0），30/超时 恒 0
        ok = (dist['阳性'] > 0 and dist['边界29'] > 0
              and dist['边界30'] == 0 and dist['超时'] == 0)
        verdict = 'PASS' if ok else 'FAIL'
        print()
        print('判据: 阳性=%d 边界29=%d 同分布；边界30=%d 超时=%d 恒0'
              % (dist['阳性'], dist['边界29'], dist['边界30'], dist['超时']))
        print('VERDICT:', verdict)
    finally:
        try:
            ws.close()
        except Exception:
            pass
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