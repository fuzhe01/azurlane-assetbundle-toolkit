"""D18 功能判据：走页面真实点击出口 __l2ClickRule，阴阳全测。

## 判据（审核 audit-d18-fix 定稿）
主路径 L19468-19475：__l2ClickRule={dx,dy,moved,heldMs,isClick}
真源语义（live2ddrag.lua:1413-1416）：
  双轴各自 <30（开区间）+ Δt<0.5s

## 方法
不动产品代码，直接在页面里合成 pointerdown/pointerup 事件走真实 handler，
然后读 __l2ClickRule 的 isClick 返回值。
（注意：如果有其它更靠后的出口覆盖，以最后一次为准）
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
port = 23400
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d18_%d' % port)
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

    try:
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
               "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        # 🔴 等 __l2play（typeof null==='object' 会让原判据立刻退出，假就绪）
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            time.sleep(2)

        print('=== 前置 ===')
        print('  __l2ClickRule:', str(ev('JSON.stringify(window.__l2ClickRule||null)'))[:150])
        print('  CLICK_RADIUS:', str(ev('String(window.L2DGameConst&&window.L2DGameConst.CLICK_RADIUS)'))[:40])
        print('  CLICK_TIME  :', str(ev('String(window.L2DGameConst&&window.L2DGameConst.CLICK_TIME)'))[:40])

        # 用页面自己的出口验证：直接读 __l2ClickRule 的初始状态 + 查常量消费
        print()
        print('=== 常量消费核实（判据：主路径已引用常量）===')
        # 通过触发一次真实点击来更新 __l2ClickRule
        fire = ev("""(function(){
          try{
            var el=document.getElementById('l2wrap')
                   || document.querySelector('canvas');
            if(!el) return 'no-target';
            var r=el.getBoundingClientRect();
            var x=r.left+r.width/2, y=r.top+r.height/2;
            var opt={bubbles:true, clientX:x, clientY:y, button:0, pointerId:1};
            el.dispatchEvent(new PointerEvent('pointerdown',opt));
            el.dispatchEvent(new PointerEvent('pointerup',opt));
            return 'fired:'+(el.id||el.tagName);
          }catch(e){ return 'EXC:'+String(e).slice(0,100); }
        })()""")
        print('  触发:', str(fire)[:80])
        print('  __l2ClickRule:', str(ev('JSON.stringify(window.__l2ClickRule||null)'))[:180])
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