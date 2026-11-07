#!/usr/bin/env python3
"""S612 用**探针同款** API（`getDrawableIndex(hitAreas[0].Id)`）重测 aersasi_3。

## 我上一版复刻脚本的错（S611）
```
我用 `hitAreas[0].Index` ⇒ 得 'no-pos'
而探针 L233 用 `core.getDrawableIndex(hitAreas[0].Id)` ⇒ 正确 API
⇒ **我的复刻脚本错，探针本身是对的**
⇒ 这个 8 次不同的「复刻脚本写错」是本轮最频繁的失误类型
```
"""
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
MODEL = 'aersasi_3'
P_ = 'ParamNeckZ'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11900
    pref = os.path.join(ROOT, '.diag', 's612_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    V = ("(()=>{try{var c=window.__l2CoreRef();"
         "var i=c.getParameterIndex(" + _j.dumps(P_) + ");"
         "return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null;}catch(e){return null;}})()")

    def v():
        return ev(V, 20)

    GEO = ("(()=>{try{"
           "var im=l2State.app.stage.children[0].internalModel;"
           "var core=im.coreModel, ppu=im.pixelsPerUnit;"
           "var cux2=im.width/ppu, cuy2=im.height/ppu;"
           "var hitAreas=im.settings.hitAreas||[];"
           "if(!hitAreas.length) return 'no-hitareas';"
           "var a0=hitAreas[0];"
           "var hi=core.getDrawableIndex(a0.Id);"
           "if(hi<0) return 'bad-index Id='+a0.Id;"
           "var pos=core.getDrawableVertexPositions(hi);"
           "if(!pos||!pos.length) return 'no-pos hi='+hi;"
           "var sx=0,sy=0,n=0;"
           "for(var k=0;k+1<pos.length;k+=2){sx+=pos[k];sy+=pos[k+1];n++;}"
           "var pvx=sx/n,pvy=sy/n;"
           "var g=l2State.app.stage.children[0].toGlobal(new PIXI.Point((pvx+cux2/2)*ppu,(cuy2/2-pvy)*ppu));"
           "var wrap=document.getElementById('l2wrap');"
           "var rect=wrap.getBoundingClientRect();"
           "return JSON.stringify({hitName:String(a0.Name),Id:a0.Id,hi:hi,n:n,"
           "pvx:+pvx.toFixed(3),pvy:+pvy.toFixed(3),"
           "px:+(rect.left+g.x).toFixed(1),py:+(rect.top+g.y).toFixed(1),"
           "rl:+rect.left.toFixed(1),rt:+rect.top.toFixed(1)});}"
           "catch(e){return 'ERR:'+e.message;}})()")

    print('\n[坐标（探针同款 API）]')
    print(' ', ev(GEO, 30))

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)

    print('\n[漂移基线 6×0.5s]')
    b = []
    for q in range(6):
        b.append(v())
        time.sleep(0.5)
    bb = [x for x in b if isinstance(x, (int, float))]
    print('  %s' % b)
    if bb:
        print('  span=%.4f' % (max(bb) - min(bb)))

    print('\n[点击 + 轨迹 20×0.2s]')
    print(' ', ev(
        "(()=>{try{var im=l2State.app.stage.children[0].internalModel;"
        "var core=im.coreModel,ppu=im.pixelsPerUnit;"
        "var cux2=im.width/ppu,cuy2=im.height/ppu;"
        "var a0=(im.settings.hitAreas||[])[0];"
        "var hi=core.getDrawableIndex(a0.Id);"
        "var pos=core.getDrawableVertexPositions(hi);"
        "var sx=0,sy=0,n=0;"
        "for(var k=0;k+1<pos.length;k+=2){sx+=pos[k];sy+=pos[k+1];n++;}"
        "var g=l2State.app.stage.children[0].toGlobal(new PIXI.Point((sx/n+cux2/2)*ppu,(cuy2/2-sy/n)*ppu));"
        "var wrap=document.getElementById('l2wrap');"
        "var rect=wrap.getBoundingClientRect();"
        "var e={bubbles:true,cancelable:true,pointerId:12,"
        "clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};"
        "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
        "window.dispatchEvent(new PointerEvent('pointerup',e));"
        "return 'sent';}catch(e){return 'ERR:'+e.message;}})()", 30))
    tr = []
    for q in range(20):
        tr.append(v())
        time.sleep(0.2)
    print('  %s' % tr)
    tt = [x for x in tr if isinstance(x, (int, float))]
    if tt:
        print('  点击后 min=%.4f max=%.4f span=%.4f' % (min(tt), max(tt), max(tt) - min(tt)))
        if bb:
            print('  ⇒ 跳出基线范围: %s' % ('是' if (max(tt) > max(bb) or min(tt) < min(bb)) else '否'))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())