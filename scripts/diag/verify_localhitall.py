#!/usr/bin/env python3
"""S647 用产品出口 `__l2LocalHitAll(cx,cy)` 验证：我给的 clientX/Y 是否真的命中。

## 已排除（S646）
```
toStage 手工公式 vs PIXI toGlobal：**差 0 px** ⇒ 坐标换算正确
⇒ 那 S640 全部播 idle，只可能是
   ① 我的 PointerEvent 没被产品监听器接受（pointerId / 事件类型 / 顺序）
   ② 产品在 onUp 里有前置 return（冷却 / pan / dragging）
```

## 本脚本
```
直接调产品的 `__l2LocalHitAll(clientX, clientY)`（它内部走 localHitAll → hitAll）
⇒ 非空 ⇒ 坐标对，问题在 pointer 事件链
⇒ 空   ⇒ 坐标或几何有问题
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

    port = 12120
    prof = os.path.join(ROOT, '.diag', 's647_%d' % os.getpid())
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

    PROBE = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const ha=(im.settings.hitAreas||[]).map(a=>{
        let idx=-1; try{idx=core.getDrawableIndex(a.Id);}catch(e){}
        return idx<0?null:{name:String(a.Name), idx:idx};
      }).filter(Boolean);
      const out=[];
      for(const a of ha){
        const p=core.getDrawableVertexPositions(a.idx);
        if(!p||!p.length) continue;
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const pvx=sx/n, pvy=sy/n;
        const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu, (cuy/2-pvy)*ppu));
        const gx=g.x, gy=g.y;
        const inView=(gx>=0&&gx<=rect.width&&gy>=0&&gy<=rect.height);
        if(!inView) continue;
        const cx=rect.left+gx, cy=rect.top+gy;
        /* 产品出口：__l2LocalHitAll(cx,cy) 走 localHitAll → hitAll */
        let lha=null;
        try{ lha=(typeof window.__l2LocalHitAll==='function')
             ? window.__l2LocalHitAll(cx,cy) : 'no-export'; }catch(e){ lha='ERR'; }
        out.push({n:a.name, cx:Math.round(cx), cy:Math.round(cy),
                  hitAll:lha});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(PROBE, 30)
    print('')
    print('=' * 94)
    print('S647 用产品 __l2LocalHitAll(cx,cy) 验证我给的坐标')
    print('=' * 94)
    try:
        rows = json.loads(r)
    except Exception:
        print('  %s' % str(r)[:300])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    for row in rows:
        ha = row.get('hitAll')
        names = [x.get('name') for x in ha] if isinstance(ha, list) else ha
        print('  %-16s (%s,%s)  __l2LocalHitAll=%s'
              % (row['n'], row['cx'], row['cy'],
                 json.dumps(names, ensure_ascii=False)))
    print('')
    hitN = sum(1 for row in rows
               if isinstance(row.get('hitAll'), list) and row['hitAll'])
    print('  ⇒ 有命中的区: %d / %d' % (hitN, len(rows)))
    print('  ⇒ 若全部有命中 ⇒ 坐标对，**问题在 pointer 事件链**')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())