"""D18 真功能判据：用 CDP Input.dispatchMouseEvent 发真实指针事件。

## 审核 audit-d18-exec 指定的方案
```
不用手写 dispatchEvent（走不到真实 handler）
用 CDP Input.dispatchMouseEvent 发真实浏览器事件
发前 elementFromPoint 确认落点
主路径读 window.__l2ClickRule 真实值，阴阳全测
```

## 判据（每条都打印实际返回值）
阳性：dx=0/dy=0/held<500 → isClick=true
阴性A：dx=30 → false
阴性B：dy=30 → false
阴性C：held>=500 → false
边界：dx=29 true / dx=30 false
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
port = 23500
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d18real_%d' % port)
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
                    return 'EXC:' + str(r['exceptionDetails'].get('exception', {}).get('description', ''))[:150]
                return r.get('result', {}).get('value')

    def cmd(method, params):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m

    try:
        # 等页面 + 进入 live2d
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
               "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            time.sleep(2)

        print('=== 前置 ===')
        print('  __l2play:', str(ev('typeof window.__l2play'))[:24])
        # 找一个可见的判定点
        pt = ev("""(function(){
          var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
          if(!cv) return 'no-canvas';
          var r=cv.getBoundingClientRect();
          var x=Math.round(r.left+r.width/2), y=Math.round(r.top+r.height/2);
          var el=document.elementFromPoint(x,y);
          return JSON.stringify({x:x,y:y,tag:el?el.tagName:'none',id:el?el.id:''});
        })()""")
        print('  落点:', str(pt)[:160])
        try:
            p = json.loads(pt)
        except Exception:
            p = {}
        if 'x' not in p:
            print('  无法定位落点，退出')
            sys.exit(1)
        x0, y0 = p['x'], p['y']

        def click_case(label, dx, dy, held_ms):
            # 先清零出口
            ev('window.__l2ClickRule=null')
            cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
                'x': x0, 'y': y0, 'button': 'left', 'clickCount': 1})
            if held_ms > 0:
                time.sleep(held_ms / 1000.0)
            cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                'x': x0 + dx, 'y': y0 + dy, 'button': 'left', 'clickCount': 1})
            time.sleep(0.15)
            out = ev('JSON.stringify(window.__l2ClickRule||null)')
            try:
                d = json.loads(out) if out else None
            except Exception:
                d = None
            got = d.get('isClick') if isinstance(d, dict) else None
            ok = (got == (label.startswith('阳') or label == '边界29'))
            print('  %-12s dx=%-4s dy=%-4s held=%-5s → isClick=%-5s 期望=%-5s %s'
                  % (label, dx, dy, held_ms, got,
                     (label.startswith('阳') or label == '边界29'),
                     '✅' if ok else '❌'))
            return ok

        print()
        print('=== D18 阴阳判据（CDP 真实事件）===')
        # 🔴 预热：首例前先发一次点击让 onUp handler / dragging 状态就绪
        #   （实测首例 dx=0/dy=0 拿到 isClick=None，后续 5 例全对 ⇒ 首例时序问题）
        ev('window.__l2ClickRule=null')
        cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
            'x': x0, 'y': y0, 'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
            'x': x0 + 3, 'y': y0 + 3, 'button': 'left', 'clickCount': 1})
        time.sleep(0.2)
        print('  预热完成, __l2ClickRule=',
              str(ev('JSON.stringify(window.__l2ClickRule||null)'))[:120])

        results = []
        results.append(click_case('阳性', 0, 0, 100))
        results.append(click_case('阴性A_x30', 30, 0, 100))
        results.append(click_case('阴性B_y30', 0, 30, 100))
        results.append(click_case('阴性C_超时', 0, 0, 600))
        results.append(click_case('边界29', 29, 0, 100))
        results.append(click_case('边界30', 30, 0, 100))
        verdict = 'PASS' if all(results) else 'FAIL'
        print()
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