#!/usr/bin/env python3
"""S680 单独查 TouchIdle2：该处 hitAll 只有它自己，却播了 touch_idle25。

## 决定性（S679）
```
TouchIdle2 idx=694
该处 hitAll = ["TouchIdle2"]  ← **只有它自己**
hitOne(产品选定) = 'TouchIdle2'  ← 产品判定命中自己（正确）
但实播 = 'touch_idle25'      ← **播错了**
⇒ 产品自己算出的命中区是 TouchIdle2，但播放的是别的组的动作
⇒ 这中间有一环错：**命中区 → 播放组**的映射
```

## 两种可能
```
A. `__l2ActionFor('TouchIdle2')` 返回的不是 touch_idle2
   （但 S676 里对 TouchIdle2 的 action 取到过 touch_idle2）
B. 产品播放时被 `fallback_idle` 或 `_std`/`groups` 兜底改成了别的组
C. 上一次残留（touch_idle25 是前面 TouchIdle18/3 播的）—— **但我已加了 idle 稳定等待**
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
NM = 'TouchIdle2'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 12900
    prof = os.path.join(ROOT, '.diag', 's680_%d' % os.getpid())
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
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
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

    def ev(expr, t=150):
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
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S680 单独查 %s / %s' % (MODEL, NM))
    print('=' * 92)

    print('\n[① __l2ActionFor(%s)]' % NM)
    print('   ', ev("(()=>{try{var f=window.__l2ActionFor;"
           "return JSON.stringify(f(%s));}catch(e){return 'ERR';}})()"
           % _j.dumps(NM), 25))

    print('\n[② 该区中心：hitAll / hitOne / 坐标]')
    DIAG = """(()=>{try{
      const NM=%s;
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===NM);
      const idx=core.getDrawableIndex(a.Id);
      const p=core.getDrawableVertexPositions(idx);
      if(!p||!p.length) return 'no-pos';
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
      const pvx=sx/n, pvy=sy/n;
      const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu,(cuy/2-pvy)*ppu));
      const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
      let all=null, one=null;
      try{ if(typeof window.__L2_HITALL==='function') all=window.__L2_HITALL(pvx,pvy); }catch(e){}
      try{ if(typeof window.__L2_HIT==='function') one=window.__L2_HIT(pvx,pvy); }catch(e){}
      return JSON.stringify({idx:idx, pvx:+pvx.toFixed(3), pvy:+pvy.toFixed(3),
        cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y),
        inView:inView, hitAll:all, hitOne:one});
    }catch(e){return 'ERR';}})()"""
    r = ev(DIAG % _j.dumps(NM), 30)
    print('   ', r)

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var st=(m.internalModel.motionManager.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    print('\n[③ 隔离点击：先等 idle，再点，轮询 15×0.2s]')
    for _ in range(12):
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.85)
        if str(ev(GRP, 20)).lower() == 'idle':
            break
    print('   点击前 =', ev(GRP, 20))
    try:
        d = json.loads(ev(DIAG % _j.dumps(NM), 30))
    except Exception:
        d = {}
    if not d.get('inView'):
        print('   该区不在视口 ⇒ 先播 touch_idle2 让其进画面')
        ev("(()=>{try{window.__l2play('touch_idle2');}catch(e){}return 1;})()", 20)
        time.sleep(1.3)
        try:
            d = json.loads(ev(DIAG % _j.dumps(NM), 30))
        except Exception:
            d = {}
    print('   坐标 =', d.get('cx'), d.get('cy'), 'hitAll =', d.get('hitAll'))
    _CX = d.get('cx', 0)
    _CY = d.get('cy', 0)
    ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
       "var e={bubbles:true,cancelable:true,pointerId:111,"
       "clientX:" + str(_CX) + ",clientY:" + str(_CY) + ",button:0};"
       "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
       "window.dispatchEvent(new PointerEvent('pointerup',e));"
       "return 'ok';}catch(err){return 'ERR';}})()", 25)
    tr = []
    for _ in range(15):
        time.sleep(0.2)
        tr.append(ev(GRP, 20))
    print('   trace =', tr)

    print('\n[④ 产品的 pill 文案（有诊断信息）]')
    print('   pill =', ev("(()=>{try{var p=document.getElementById('l2Hit');"
          "return p?String(p.textContent):'no';}catch(e){return 'ERR';}})()", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())