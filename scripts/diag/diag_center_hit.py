#!/usr/bin/env python3
"""S660 定位真根因：点 TouchIdle1 的中心，`localHit` 返回的却是 TouchSpecial。

## 决定性（S659 插桩）
```
点 TouchIdle1 中心 (846,477)
⇒ __l2ActionFor 被调用一次，参数 = **'TouchSpecial'**（不是 TouchIdle1）
⇒ pill = 「丝袜 · Stock1 → 0」
⇒ 产品命中的区是 TouchSpecial，不是 TouchIdle1
```

## 判据
```
`localHit(cx,cy)` 用的是 `mdl.toLocal(...)` + `P2V` + `hitAt`
而 `hitAt` = `hitAll` + **idx 最大者胜**
⇒ TouchSpecial 的 idx 若 > TouchIdle1 的 idx，且两者几何重叠 ⇒ TouchSpecial 赢
⇒ 需要看：① 两个区的 idx ② 几何是否重叠 ③ toLocal 反解是否精确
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

    port = 12280
    prof = os.path.join(ROOT, '.diag', 's660_%d' % os.getpid())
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
    print('=' * 94)
    print('S660 点 TouchIdle1 中心 → localHit 实际返回什么')
    print('=' * 94)

    R = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const haAll=(im.settings.hitAreas||[]).map(a=>{
        let idx=-1; try{idx=core.getDrawableIndex(a.Id);}catch(e){}
        return idx<0?null:{name:String(a.Name), idx:idx, Id:String(a.Id)};
      }).filter(Boolean);
      const center=(nm)=>{
        const a=haAll.find(x=>x.name===nm); if(!a) return null;
        const p=core.getDrawableVertexPositions(a.idx);
        if(!p||!p.length) return null;
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
        return {pvx:sx/n, pvy:sy/n};
      };
      const out=[];
      for(const nm of ['TouchIdle1','TouchIdle7','TouchIdle20','TouchIdle14']){
        const c=center(nm); if(!c) { out.push({n:nm, err:'no-center'}); continue; }
        const g=mdl.toGlobal(new PIXI.Point((c.pvx+cux/2)*ppu,(c.pvy-cuy/2)*-1*ppu));
        /* 产品同款：toLocal 再 P2V 再 hitAt */
        const lp=mdl.toLocal(new PIXI.Point(rect.left+g.x-rect.left, rect.top+g.y-rect.top));
        const pv={x:lp.x/ppu-cux/2, y:cuy/2-lp.y/ppu};
        const hit=(typeof window.__L2_HIT==='function')?window.__L2_HIT(pv.x,pv.y):null;
        const all=(typeof window.__L2_HITALL==='function')?window.__L2_HITALL(pv.x,pv.y):null;
        const cx=rect.left+g.x, cy=rect.top+g.y;
        /* 也试：直接用 __l2LocalHitAll */
        const lha=(typeof window.__l2LocalHitAll==='function')
          ? window.__l2LocalHitAll(cx,cy) : null;
        out.push({n:nm, pv:[+pv.x.toFixed(2),+pv.y.toFixed(2)],
                  cx:Math.round(cx), cy:Math.round(cy),
                  hitByV:hit, hitAllByV:all,
                  hitAllByCX:(Array.isArray(lha)?lha.map(o=>o.name):lha)});
      }
      /* idx 对比 */
      const idxOf=(nm)=>{ const a=haAll.find(x=>x.name===nm); return a?a.idx:null; };
      return JSON.stringify({rows:out,
        idx:{TouchIdle1:idxOf('TouchIdle1'), TouchSpecial:idxOf('TouchSpecial'),
             TouchBody:idxOf('TouchBody'), TouchIdle7:idxOf('TouchIdle7')}});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(R, 30)
    print('  ' + str(r)[:1200])

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())