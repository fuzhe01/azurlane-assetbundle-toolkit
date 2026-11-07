#!/usr/bin/env python3
"""S662 插桩 S661 单链判据的每个中间量（为何 cb 仍未被清空）。

## 现状（S659 复测）
```
点 TouchIdle1 ⇒ `__l2ActionFor` 调用记录 **空** ⇒ 动作分支没走到
             ⇒ pill = 「丝袜 · Stock1 → 0」 ⇒ **cb 仍在**
⇒ S661 判据应清空（因为 Stock1 不是 TouchIdle1 自己的装扮）
⇒ 说明判据里的某个前提不成立
```

## 要查的
```
① `window.__l2Rows()` 返回多少行、有没有 touchidle1 的 circle 条目
② `name` 在那一刻的值（是 'TouchIdle1' 还是别的）
③ `cb.id` 的值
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

    port = 12300
    prof = os.path.join(ROOT, '.diag', 's662_%d' % os.getpid())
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
    print('S662 S661 判据的中间量')
    print('=' * 92)

    print('\n[① window.__l2Rows() 有多大、含哪些 touchidle/circle 条目]')
    print('  ', ev("""(()=>{try{
      const f=window.__l2Rows;
      if(typeof f!=='function') return 'no-export';
      const rs=f()||[];
      const circ=rs.filter(function(r){return r&&r.kind==='circle'&&r.param;});
      const idle1=rs.filter(function(r){
        return String(r.draw||'').toLowerCase()==='touchidle1';});
      return JSON.stringify({total:rs.length, circleN:circ.length,
        circleSample:circ.slice(0,6).map(function(r){
          return [String(r.draw),String(r.param)];}),
        idle1Rows:idle1.map(function(r){
          return {draw:String(r.draw||''), kind:String(r.kind||''),
                  param:String(r.param||'')};})});
    }catch(e){return 'ERR:'+e.message;}})()""", 30))

    print('\n[② 产品 __l2HitInfo / __L2_HITUSE 是否含 touchidle1]')
    print('   HITUSE 有 touchidle1:', ev("""(()=>{try{
      const f=window.__L2_HITUSE;
      if(typeof f!=='function') return 'no-export';
      const a=f()||[];
      return JSON.stringify({n:a.length,
        has1:a.some(function(x){return String(x).toLowerCase()==='touchidle1';})});
    }catch(e){return 'ERR';}})()""", 25))

    print('\n[③ 点击 TouchIdle1，插桩 S661 判据的关键值]')
    # 用 __l2LocalHitAll 拿 cb 候选，同时看 name
    print('   __l2LocalHitAll(不适用) 改用 __L2_HIT')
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
      const cx=rect.left+g.x, cy=rect.top+g.y;
      /* 复刻产品的 localHit：toLocal → P2V → __L2_HIT */
      const lp=mdl.toLocal(new PIXI.Point(g.x,g.y));
      const pv={x:lp.x/ppu-cux/2, y:cuy/2-lp.y/ppu};
      const hit=(typeof window.__L2_HIT==='function')?window.__L2_HIT(pv.x,pv.y):null;
      return JSON.stringify({cx:Math.round(cx), cy:Math.round(cy),
        pv:[+pv.x.toFixed(2),+pv.y.toFixed(2)], nameByHit:hit});
    }catch(e){return 'ERR:'+e.message;}})()""", 25)
    print('   ', CX)

    try:
        pp = json.loads(CX)
    except Exception:
        pp = {'cx': 0, 'cy': 0}
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
    time.sleep(1.0)
    ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
       "var e={bubbles:true,cancelable:true,pointerId:61,"
       "clientX:" + str(pp.get('cx')) + ",clientY:" + str(pp.get('cy')) + ",button:0};"
       "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
       "window.dispatchEvent(new PointerEvent('pointerup',e));"
       "return 'ok';}catch(err){return 'ERR';}})()", 25)
    time.sleep(1.3)
    print('   pill:', ev("(()=>{try{var p=document.getElementById('l2Hit');"
          "return p?String(p.textContent):'no';}catch(e){return 'ERR';}})()", 20))
    print('   currentGroup:', ev("(()=>{try{var m=window.__l2ModelRef();"
          "var st=(m.internalModel.motionManager.state)||{};"
          "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())