#!/usr/bin/env python3
"""S657 实地验证 S656 的判据：在 onUp 那一刻 `__l2ActionFor(name)` 能否拿到 action。

## 关键
```
代码结构已正确（L11657 `})()){ cb=null; }`）
⇒ 但 TouchIdle* 仍不播 ⇒ `_am656` 拿到 null，或返回值被别处覆盖
⇒ 需要**运行时**看：点击时 name 是什么、__l2ActionFor(name) 返回什么
```
## 方式
```
在页面注入一个 wrapper，记录最近一次 onUp 的 name / __l2ActionFor(name) / cb
⇒ 点击一次后读出来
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
MODEL = 'ougen_8'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 12220
    prof = os.path.join(ROOT, '.diag', 's657_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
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
        CT.kill_tree(proc.pid, profile=prof)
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
                    return 'EXC:' + str(d.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('')
    print('=' * 92)
    print('S657 运行时看 TouchIdle1 点击那一刻')
    print('=' * 92)

    # ① 先测 __l2ActionFor 本身
    print('\n[① __l2ActionFor("TouchIdle1")]')
    print('   ', ev("(()=>{try{var f=window.__l2ActionFor;"
           "return JSON.stringify(f('TouchIdle1'));}catch(e){return 'ERR';}})()", 25))

    # ② 检查 cosmetic：costumeHitV 给的是什么
    print('\n[② TouchIdle1 中心点的 costumeHitV]')
    print('   ', ev("""(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)==='TouchIdle1');
      const idx=core.getDrawableIndex(a.Id);
      const p=core.getDrawableVertexPositions(idx);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
      const pvx=sx/n, pvy=sy/n;
      const ch=(typeof window.__costumeHitV==='function')
        ? window.__costumeHitV(pvx,pvy) : null;
      return JSON.stringify({pvx:+pvx.toFixed(2), pvy:+pvy.toFixed(2),
        ch: ch? {id:ch.id, nVis:ch.nVis, _fromMarker:!!ch._fromMarker,
                 owner:ch.owner||ch._owner||null} : null});
    }catch(e){return 'ERR:'+e.message;}})()""", 30))

    # ③ 点击后读 pill（产品有诊断文案）
    print('\n[③ 点击 TouchIdle1 后读产品 pill]')
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
    time.sleep(1.0)
    pos = ev("""(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)==='TouchIdle1');
      const idx=core.getDrawableIndex(a.Id);
      const p=core.getDrawableVertexPositions(idx);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
      const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
      return JSON.stringify({cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y)});
    }catch(e){return 'ERR';}})()""", 25)
    try:
        pp = json.loads(pos)
    except Exception:
        pp = {}
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
    time.sleep(0.9)
    _CX = pp.get('cx', 0)
    _CY = pp.get('cy', 0)
    ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
       "var e={bubbles:true,cancelable:true,pointerId:41,"
       "clientX:" + str(_CX) + ",clientY:" + str(_CY) + ",button:0};"
       "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
       "window.dispatchEvent(new PointerEvent('pointerup',e));"
       "return 'ok';}catch(err){return 'ERR';}})()", 25)
    time.sleep(1.2)
    print('   pill =', ev("(()=>{try{var p=document.getElementById('l2Hit');"
          "return p?String(p.textContent):'no-pill';}catch(e){return 'ERR';}})()", 20))
    print('   currentGroup =', ev("(()=>{try{var m=window.__l2ModelRef();"
          "var st=(m.internalModel.motionManager.state)||{};"
          "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()", 20))
    print('   ghostSkip =', ev("(window.__l2GhostSkip||0)", 20))
    print('   armedBlocked =', ev("(window.__l2ArmedBlocked||0)", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())