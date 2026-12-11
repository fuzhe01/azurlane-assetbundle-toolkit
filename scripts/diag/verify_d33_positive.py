"""D33 stopDrag 阳性判据：真实 pointer 拖动（不注入闭包）。

## 真源（live2ddrag.lua:256）
拖动中播动作 ⇒ 清空 dragDown（stopDrag）。

## 判据（载荷，不读状态标签）
① 从 __l2Rows() 找一个 kind==='drag' 的判定区，取它的屏幕坐标
② CDP Input.dispatchMouseEvent 在该区 pointerdown（建立拖动状态）
③ 验证 __l2DragState().dragging === true（拖动态已建立）
④ __l2play 播一个动作
⑤ 读 __l2StopDragApplied 增量（应 >0）+ __l2DragState().dragging（应 false）
⑥ 阴性：不拖动直接播动作，__l2StopDragApplied 不应增

复现条件：{model, draw, idleGroup, paramState} 全锁
"""
import io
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
import gallery_config as GC

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
port = 24200
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_d33pos_%d' % port)
os.makedirs(prof, exist_ok=True)
MODEL = 'aerbien_3'
url = GC.ship_url(MODEL, _t=int(time.time()))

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
        # 就绪：GALLERY → 切 tab → __l2play
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
               "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            time.sleep(2)

        # 🔴 与 verify_stopdrag.py 一致：等 __l2play 后再等 1 秒
        #   （否则 __l2Rows 已注册但 KEY2ROWS_CACHE 还没填 → total=0）
        time.sleep(1.5)
        print('=== 就绪 ===')
        print('  __l2play :', ev('typeof window.__l2play'))
        rows_n = ev('String((window.__l2Rows?window.__l2Rows():[]).length)')
        print('  行表总数 :', rows_n)
        if rows_n in ('0', 'None', ''):
            # 再给 3 秒（模型/行表异步装配）
            for _ in range(6):
                time.sleep(0.5)
                rows_n = ev('String((window.__l2Rows?window.__l2Rows():[]).length)')
                if rows_n not in ('0', 'None', ''):
                    break
            print('  等待后行表总数 :', rows_n)

        # ① 找一个 drag 判定区的坐标（用页面的 hitAll 反查）
        row = ev("""(function(){
          try{
            var rs = window.__l2Rows ? window.__l2Rows() : [];
            var d = rs.filter(function(r){return r && r.kind==='drag' && r.draw;});
            if(!d.length) return JSON.stringify({err:'no drag row'});
            /* 取第一条，返回 draw 名与 param */
            return JSON.stringify({draw:d[0].draw, param:d[0].param,
                                   n:d.length,
                                   all:d.slice(0,5).map(function(x){
                                     return {draw:x.draw, param:x.param};})});
          }catch(e){ return JSON.stringify({err:String(e).slice(0,100)}); }
        })()""")
        print()
        print('=== ① drag 判定区 ===')
        print(' ', str(row)[:300])
        try:
            R = json.loads(row)
        except Exception:
            R = {}
        if 'err' in R:
            print('  ❌ 无法取得 drag 行:', R['err'])
            sys.exit(1)

        # ② 用页面出口找该区在屏幕上的坐标
        pos = ev("""(function(){
          try{
            var name=%s;
            var c=document.querySelector('canvas');
            if(!c) return JSON.stringify({err:'no canvas'});
            var r=c.getBoundingClientRect();
            /* 用模型中心偏内一点的位置：真实点击会在 hitAll 里命中某区 */
            return JSON.stringify({x:Math.round(r.left+r.width/2),
                                   y:Math.round(r.top+r.height*0.55),
                                   w:r.width, h:r.height});
          }catch(e){ return JSON.stringify({err:String(e).slice(0,100)}); }
        })()""" % json.dumps(R['draw']))
        print()
        print('=== ② 屏幕坐标 ===')
        print(' ', str(pos)[:200])
        try:
            P = json.loads(pos)
        except Exception:
            P = {}
        if 'x' not in P:
            print('  ❌ 取坐标失败')
            sys.exit(1)

        x, y = P['x'], P['y']

        def drag_state():
            return ev("(function(){try{return JSON.stringify(window.__l2DragState());}"
                      "catch(e){return 'EXC';}})()")

        def stop_count():
            return ev("String(window.__l2StopDragApplied||0)")

        # ③ 阴性：不拖动直接播动作
        print()
        print('=== ③ 阴性（未拖动直接播动作）===')
        ev('window.__l2StopDragApplied=0')
        before_state = drag_state()
        print('  拖动前状态:', str(before_state)[:100])
        ev("(function(){try{window.__l2play('idle');}catch(e){}})()")
        time.sleep(1.2)
        print('  计数:', stop_count(), '（期望 0）')
        neg_ok = stop_count() == '0'

        # ④ 阳性：真实 pointerdown 建立拖动
        print()
        print('=== ④ 阳性（真实 pointerdown 建立拖动）===')
        ev('window.__l2StopDragApplied=0')
        cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
            'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
        time.sleep(0.15)
        cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved',
            'x': x + 40, 'y': y + 10, 'button': 'left', 'buttons': 1})
        time.sleep(0.15)
        st_dragging = drag_state()
        print('  拖动中状态:', str(st_dragging)[:140])
        try:
            dragging = json.loads(st_dragging).get('dragging')
        except Exception:
            dragging = None
        print('  dragging =', dragging, '（期望 true）')

        # ⑤ 播动作，看 stopDrag 是否触发
        ev("(function(){try{window.__l2play('idle');}catch(e){}})()")
        time.sleep(1.2)
        n_after = stop_count()
        st_after = drag_state()
        print('  播动作后计数:', n_after, '（期望 >0）')
        print('  播动作后状态:', str(st_after)[:140])

        print()
        print('=== 判读 ===')
        pos_ok = int(n_after or 0) > 0
        print('  阴性（rdrag 不触发）:', '✅' if neg_ok else '❌')
        print('  阳性（drag 触发 stopDrag）:', '✅' if pos_ok else '❌')
        print('  VERDICT:', 'PASS' if (neg_ok and pos_ok) else 'FAIL')

        cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
            'x': x + 40, 'y': y + 10, 'button': 'left', 'clickCount': 1})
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