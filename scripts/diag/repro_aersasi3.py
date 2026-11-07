#!/usr/bin/env python3
"""S611 精确复刻 aersasi_3 的 headClick 全流程（含 S610 的漂移基线），打印每步。

## 已知
```
S607：直接调 __costumeToggle('ParamNeckZ') ⇒ v -7.6369 → 30 ✅ 功能正常
S609：无操作时自漂移 4.58（20×0.5s）
S610 后：探针读到 DRIFT=1.8352..1.8352（此刻稳定）
⇒ 但 paramChanged 仍 false ⇒ 点击后值没有跳出漂移区间
```

## 本脚本
```
① 用探针同款坐标算法算 g（热区顶点中心）
② 测漂移基线（6×0.5s）
③ 发 pointerdown(wrap) + pointerup(window)（探针原写法）
④ 逐 0.2s 读 15 次，打印值
⑤ 再试 pointerdown+pointerup 都在 wrap（对照）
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

    port = 11880
    pref = os.path.join(ROOT, '.diag', 's611_%d' % os.getpid())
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
           "var app=l2State.app,m=app.stage.children[0],im=m.internalModel;"
           "var core=im.coreModel, ppu=im.pixelsPerUnit;"
           "var cux2=im.width/ppu, cuy2=im.height/ppu;"
           "var hitAreas=im.settings.hitAreas||[];"
           "if(!hitAreas.length) return 'no-hitareas';"
           "var hi=hitAreas[0].Index;"
           "var pos=core.getDrawableVertexPositions(hi);"
           "if(!pos||!pos.length) return 'no-pos';"
           "var sx=0,sy=0,n=0;"
           "for(var k=0;k+1<pos.length;k+=2){sx+=pos[k];sy+=pos[k+1];n++;}"
           "var pvx=sx/n,pvy=sy/n;"
           "var g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu,(cuy2/2-pvy)*ppu));"
           "var wrap=document.getElementById('l2wrap');"
           "var rect=wrap.getBoundingClientRect();"
           "return JSON.stringify({gx:+g.x.toFixed(2),gy:+g.y.toFixed(2),"
           "px:+(rect.left+g.x).toFixed(2),py:+(rect.top+g.y).toFixed(2),"
           "hit:String(hitAreas[0].Name),n:n});}"
           "catch(e){return 'ERR:'+e.message;}})()")

    print('\n[坐标] %s' % ev(GEO, 30))

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)

    print('\n[① 漂移基线 6×0.5s]')
    b = []
    for q in range(6):
        x = v()
        b.append(x)
        time.sleep(0.5)
    bb = [x for x in b if isinstance(x, (int, float))]
    print('  %s' % b)
    if bb:
        print('  min=%.4f max=%.4f span=%.4f' % (min(bb), max(bb), max(bb) - min(bb)))

    print('\n[② pointerdown(wrap) + pointerup(window)]')
    print('  ', ev(
        "(()=>{try{var wrap=document.getElementById('l2wrap');"
        "var rect=wrap.getBoundingClientRect();"
        "var hit=(l2State.app.stage.children[0].internalModel.settings.hitAreas||[])[0];"
        "var core=l2State.app.stage.children[0].internalModel.coreModel;"
        "var im=l2State.app.stage.children[0].internalModel;"
        "var ppu=im.pixelsPerUnit,cux2=im.width/ppu,cuy2=im.height/ppu;"
        "var pos=core.getDrawableVertexPositions(hit.Index);"
        "var sx=0,sy=0,n=0;"
        "for(var k=0;k+1<pos.length;k+=2){sx+=pos[k];sy+=pos[k+1];n++;}"
        "var g=l2State.app.stage.children[0].toGlobal(new PIXI.Point((sx/n+cux2/2)*ppu,(cuy2/2-sy/n)*ppu));"
        "var e={bubbles:true,cancelable:true,pointerId:10,"
        "clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};"
        "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
        "window.dispatchEvent(new PointerEvent('pointerup',e));"
        "return 'sent@'+Math.round(rect.left+g.x)+','+Math.round(rect.top+g.y);}"
        "catch(e){return 'ERR:'+e.message;}})()", 30))

    print('  点击后轨迹（15×0.2s）:')
    t1 = []
    for q in range(15):
        x = v()
        t1.append(x)
        time.sleep(0.2)
    print('   %s' % t1)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())