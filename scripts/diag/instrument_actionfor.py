#!/usr/bin/env python3
"""S659 插桩确认 S656 判据是否真的执行（记录日志到 window）。

## 为什么必须插桩
```
S657/S658 已确认：`__l2ActionFor` 能拿到 action、`cb.owner` 恒 null
⇒ 按代码逻辑 S656 应返回 true ⇒ cb=null ⇒ 走动作
⇒ 但实测仍播 idle ⇒ **代码没执行到，或执行后被别处覆盖**
⇒ 必须插桩记录每一步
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

    port = 12260
    prof = os.path.join(ROOT, '.diag', 's659_%d' % os.getpid())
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

    # 关键：包装 __l2ActionFor，记录每次被调用时的名字与结果
    print('')
    print('=' * 90)
    print('S659 插桩：__l2ActionFor 调用记录 + 点击后状态')
    print('=' * 90)
    print('  插桩:', ev("""(()=>{try{
      const f=window.__l2ActionFor;
      if(!f||f.__w) return 'already';
      window.__afLog=[];
      const w=function(n){
        const r=f.apply(this,arguments);
        try{ window.__afLog.push([String(n), r&&r.action?String(r.action):null]); }catch(e){}
        return r;
      };
      w.__w=1;
      window.__l2ActionFor=w;
      return 'wrapped';
    }catch(e){return 'ERR:'+e.message;}})()""", 25))

    # 点 TouchIdle1，然后读日志
    CX = ev("""(()=>{try{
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
    print('\n  TouchIdle1 坐标:', CX)
    try:
        pp = json.loads(CX)
    except Exception:
        pp = {'cx': 0, 'cy': 0}

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
    time.sleep(1.0)
    ev("(()=>{try{window.__afLog=[];}catch(e){}return 1;})()", 20)
    ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
       "var e={bubbles:true,cancelable:true,pointerId:51,"
       "clientX:" + str(pp.get('cx')) + ",clientY:" + str(pp.get('cy')) + ",button:0};"
       "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
       "window.dispatchEvent(new PointerEvent('pointerup',e));"
       "return 'ok';}catch(err){return 'ERR';}})()", 25)
    time.sleep(1.4)

    print('  __l2ActionFor 调用记录:', ev("(()=>{try{return JSON.stringify(window.__afLog||[]);}catch(e){return 'ERR';}})()", 25))
    print('  currentGroup:', ev("(()=>{try{var m=window.__l2ModelRef();"
          "var st=(m.internalModel.motionManager.state)||{};"
          "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()", 20))
    print('  pill:', ev("(()=>{try{var p=document.getElementById('l2Hit');"
          "return p?String(p.textContent):'no-pill';}catch(e){return 'ERR';}})()", 20))
    print('  ghostSkip:', ev("(window.__l2GhostSkip||0)", 20))
    print('  内置 __l2ActionFor 是否存在:', ev("typeof window.__l2ActionFor", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())