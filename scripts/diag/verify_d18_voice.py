"""D18 语音点击运行时判据（静态立绘视图 imgStage）。

## 边界（D18_VOICE_PATH_SCOPE.md）
L2869 语音点击在静态立绘/Spine 路径，不在 Live2D。
⇒ 必须在静态视图测，clickEl=imgStage

## 载荷判据（不读状态标签）
playTap → speak → showSub → #mSub 加 class 'on' + 正文文本
判据：每次点击前清字幕，点击后读 #mSub 是否出现新正文

阴阳：
  阳性 dx=0 held=100  → 有字幕
  阴性A dx=30         → 无字幕
  阴性B dy=30         → 无字幕
  阴性C held=600      → 无字幕
  边界 29 有 / 30 无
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
port = 23600
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d18voice_%d' % port)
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
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)

        # 确认在静态视图（默认 painting），imgStage 存在
        pt = ev("""(function(){
          var el=document.getElementById('imgStage');
          if(!el) return 'no-imgStage';
          var r=el.getBoundingClientRect();
          var x=Math.round(r.left+r.width/2), y=Math.round(r.top+r.height/2);
          var hit=document.elementFromPoint(x,y);
          return JSON.stringify({x:x,y:y,w:r.width,h:r.height,
                                 hit:hit?(hit.id||hit.tagName):'none',
                                 sub:!!document.getElementById('mSub')});
        })()""")
        print('=== 静态立绘落点 ===')
        print(' ', str(pt)[:180])
        try:
            p = json.loads(pt)
        except Exception:
            p = {}
        if 'x' not in p or p.get('w', 0) < 50:
            print('  静态立绘不可用，退出')
            sys.exit(1)
        x0, y0 = p['x'], p['y']

        def read_sub():
            return ev("""(function(){
              var el=document.getElementById('mSub');
              if(!el) return '';
              return (el.classList.contains('on')?el.textContent:'').slice(0,80);
            })()""")

        def voice_case(label, dx, dy, held_ms):
            # 彻底清字幕 + 停音频（避免跨 case 竞态，审核建议）
            ev("(function(){ try{ if(window.__l2HideSub) window.__l2HideSub(); " 

               " if(window.__l2StopVoice) window.__l2StopVoice(); }catch(e){} })()")
            time.sleep(0.15)
            cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
                'x': x0, 'y': y0, 'button': 'left', 'clickCount': 1})
            if held_ms > 0:
                time.sleep(held_ms / 1000.0)
            cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                'x': x0 + dx, 'y': y0 + dy, 'button': 'left', 'clickCount': 1})
            # 🔴 审核要求：字幕走 audio 异步（loadedmetadata 或 1200ms 兜底），
            #   固定等 300ms 会假阴性（连阳性都翻车）⇒ 轮询最多 1500ms
            sub = ''
            for _w in range(30):
                time.sleep(0.05)
                sub = read_sub()
                if sub and str(sub).strip():
                    break
            got = bool(sub and str(sub).strip())
            want = label in ('阳性', '边界29')
            ok = (got == want)
            print('  %-12s dx=%-4s dy=%-4s held=%-5s → 字幕=%s 期望=%s %s'
                  % (label, dx, dy, held_ms,
                     repr(sub)[:40], want, '✅' if ok else '❌'))
            return ok

        print()
        print('=== 阳性锚点：直接调 playTap 确认字幕链路 ===')
        anchor = ev("(function(){ try{ if(typeof playTap!=='function') return 'no-playTap';" 

                    " var r=playTap('aerbien_3','touch_body'); return 'ret:'+r; }catch(e){ return 'EXC:'+String(e).slice(0,100); }})()")
        print('  playTap:', str(anchor)[:100])
        time.sleep(0.4)
        print('  mSub   :', str(ev("(function(){var e=document.getElementById('mSub');" 

                                  "return e?JSON.stringify({on:e.classList.contains('on'),text:e.textContent.slice(0,50)}):'none'})()"))[:150])

        print()
        print('=== D18 语音点击阴阳判据（静态立绘，CDP真实事件）===')
        # 预热
        cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
            'x': x0, 'y': y0, 'button': 'left', 'clickCount': 1})
        cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
            'x': x0 + 2, 'y': y0 + 2, 'button': 'left', 'clickCount': 1})
        time.sleep(0.3)

        results = []
        results.append(voice_case('阳性', 0, 0, 100))
        results.append(voice_case('阴性A_x30', 30, 0, 100))
        results.append(voice_case('阴性B_y30', 0, 30, 100))
        results.append(voice_case('阴性C_超时', 0, 0, 600))
        results.append(voice_case('边界29', 29, 0, 100))
        results.append(voice_case('边界30', 30, 0, 100))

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