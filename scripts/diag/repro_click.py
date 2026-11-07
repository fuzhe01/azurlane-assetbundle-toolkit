#!/usr/bin/env python3
"""S608 复刻 interact_verify 的 headClick 点击（aersasi_3），看产品是否响应。

## 关键差异（实测线索）
```
产品侧直接调 __costumeToggle('ParamNeckZ') ⇒ v 从 -7.6369 → 30 ✅（S607 实测）
探针侧 dispatch PointerEvent(pointerdown/pointerup) at rect.left+g.x ⇒ paramChanged=false
⇒ 说明 **合成 PointerEvent 没触发产品的 onUp/costumeToggle**
⇒ 可能原因：产品监听的是 pointerup 在 window 上、或需要 pointerId 匹配、
   或需要 moved=false 判定、或 canonical 的 pointerdown 在 wrap 而 pointerup 在 window 导致配对失败
```

## 本脚本
① 复刻探针的点击（pointerdown on wrap + pointerup on window）
② 再试 pointerdown + pointerup **都在 wrap**
③ 再试 pointerdown + pointerup **都在 window**
⇒ 找出哪种能触发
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

    port = 11840
    pref = os.path.join(ROOT, '.diag', 's608_%d' % os.getpid())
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

    # 计算热区中心坐标（复刻探针）
    GEO = ("(()=>{try{var app=l2State.app,m=app.stage.children[0],im=m.internalModel,"
           "core=im.coreModel,ppu=im.pixelsPerUnit;"
           "var cux2=im.width/ppu,cuy2=im.height/ppu;"
           "var hitAreas=im.settings.hitAreas||[];"
           "var hi=hitAreas[0]&&hitAreas[0].Index;"
           "var p=core.getDrawableVertexPositions(hi);"
           "var sx=0,sy=0,n=0;"
           "for(var k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}"
           "var pvx=sx/n,pvy=sy/n;"
           "var g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu,(cuy2/2-pvy)*ppu));"
           "var wrap=document.getElementById('l2wrap'),rect=wrap.getBoundingClientRect();"
           "return JSON.stringify({gx:g.x,gy:g.y,rl:rect.left,rt:rect.top,"
           "px:rect.left+g.x,py:rect.top+g.y,"
           "hitName:String(hitAreas[0]&&hitAreas[0].Name)});}"
           "catch(e){return 'ERR:'+e;}})()")
    geo = ev(GEO, 30)
    print('\n[坐标] %s' % geo)

    print('\n监控产品侧 onUp / costumeToggle 是否有日志口:')
    for nm in ('__l2ClickDbg', '__costumeLast', '__l2OnUpDbg'):
        print('  %-18s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    print('\n[试验 A：pointerdown on wrap + pointerup on window（探针原写法）]')
    v0 = v()
    print('  点击前 v=%s' % v0)
    print('  ', ev(
        "(()=>{try{var wrap=document.getElementById('l2wrap');"
        "var g=" + geo + ";"
        "var e={bubbles:true,cancelable:true,pointerId:10,clientX:g.px,clientY:g.py,button:0};"
        "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
        "window.dispatchEvent(new PointerEvent('pointerup',e));"
        "return 'sent';}catch(e){return 'ERR:'+e;}})()", 30))
    time.sleep(2.0)
    print('  点击后 v=%s' % v())

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.0)

    print('\n[试验 B：pointerdown + pointerup 都在 wrap]')
    v0b = v()
    print('  点击前 v=%s' % v0b)
    print('  ', ev(
        "(()=>{try{var wrap=document.getElementById('l2wrap');"
        "var g=" + geo + ";"
        "var e={bubbles:true,cancelable:true,pointerId:11,clientX:g.px,clientY:g.py,button:0};"
        "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
        "wrap.dispatchEvent(new PointerEvent('pointerup',e));"
        "return 'sent';}catch(e){return 'ERR:'+e;}})()", 30))
    time.sleep(2.0)
    print('  点击后 v=%s' % v())

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())