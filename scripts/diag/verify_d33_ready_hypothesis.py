"""只读验证"没进视图"假设：用正确就绪路径读 D33 出口。

## 上一轮的假设（未验证）
verify_stopdrag.py 只等 __l2ModelRef，不切 tab ⇒ total=0 是假无数据

## 本脚本（只读，不改任何文件）
用已多次验证的正确路径：
  ① 等 GALLERY
  ② 反复点 live2d tab
  ③ 等 __l2play === 'function'（不是 __l2ApplyModel）
  ④ 读 __l2Rows() / __l2DragState() / __l2StopDragApplied

判据（贴真实返回值）：
  - 不切 tab 时：__l2Rows 是否 undefined / total=0
  - 切 tab 后：__l2Rows 是否有行、kind 字段是否保留
  两者对比才能证明假设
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
port = 23900
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d33view_%d' % port)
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

        SNAP = """(function(){
          var o={};
          o.modelRef = typeof window.__l2ModelRef;
          o.applyModel = String(!!(window.__l2ModelRef&&window.__l2ModelRef()));
          o.play = typeof window.__l2play;
          o.tab = (function(){var t=document.getElementById('mTabs');
            if(!t)return 'no-tabs';
            for(var i=0;i<t.children.length;i++){var c=t.children[i];
              if(c.classList&&c.classList.contains('on'))
                return (c.dataset&&c.dataset.k)||'?';}return 'none'})();
          o.rowsType = typeof window.__l2Rows;
          try{
            var rs = (typeof window.__l2Rows==='function') ? window.__l2Rows() : null;
            o.rowsN = rs ? rs.length : null;
            o.dragN = rs ? rs.filter(function(x){return x&&x.kind==='drag';}).length : null;
            o.firstRowKeys = (rs&&rs[0]) ? Object.keys(rs[0]).slice(0,12) : null;
          }catch(e){ o.rowsErr = String(e).slice(0,100); }
          o.dragState = typeof window.__l2DragState;
          o.stopApplied = typeof window.__l2StopDragApplied;
          return JSON.stringify(o);
        })()"""

        print('=== 切 tab 之前（verify_stopdrag.py 的就绪状态）===')
        before = ev(SNAP)
        print(' ', str(before)[:400])

        # 正确路径：反复点 tab + 等 __l2play
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
               "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        clicks = 0
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            clicks += 1
            time.sleep(2)

        print()
        print('=== 切 tab %d 次 + 等 __l2play 之后 ===' % clicks)
        after = ev(SNAP)
        print(' ', str(after)[:500])

        # 判读
        try:
            b, a = json.loads(before), json.loads(after)
        except Exception:
            print('解析失败，退出')
            sys.exit(1)

        print()
        print('=== 假设判读 ===')
        print('  切前: play=%s rows=%s drag=%s tab=%s'
              % (b.get('play'), b.get('rowsN'), b.get('dragN'), b.get('tab')))
        print('  切后: play=%s rows=%s drag=%s tab=%s'
              % (a.get('play'), a.get('rowsN'), a.get('dragN'), a.get('tab')))
        supported = (b.get('rowsN') in (None, 0)
                     and a.get('rowsN', 0) > 0 and a.get('dragN', 0) > 0)
        print('  「没进视图导致 total=0」假设:', '✅ 成立' if supported else '❌ 不成立')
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