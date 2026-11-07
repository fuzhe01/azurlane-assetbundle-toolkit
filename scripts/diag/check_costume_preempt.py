#!/usr/bin/env python3
"""S648 验证假设：真实点击被「装扮/状态热区」抢占（`stateDown` 分支 return）。

## 假设（S647 结论推出）
```
`onDown` 会先判 splitHitAt → 装扮热区 → stateFind
`onUp` 的 L11478：if(stateDown){ ... toggleState(st,true); return; }
⇒ 若某区在 onDown 时被认定为「状态热区」，onUp 就走 toggle 并 **return**
   ⇒ 不会走 L11630 的 `fireTrigger(am, name, isDrag)`
   ⇒ 用户点它 → 参数变了（或没变）但**动作不播** ⇒ 看起来「效果不对」
```

## 判据
```
用产品出口逐个看：每个区的中心点是否被 **装扮/状态热区** 命中
  ① __l2CostumeAreaOf / costumeHitV —— 装扮热区
  ② stateFind —— 状态热区
⇒ 若命中，则该区点击后走 toggle 而非播动作 ⇒ 与真源不符（真源 type=2 只播动作）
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

    port = 12140
    prof = os.path.join(ROOT, '.diag', 's648_%d' % os.getpid())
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

    # 先看产品有哪些装扮/状态入口
    print('')
    print('=' * 94)
    print('S648 产品的装扮/状态热区入口')
    print('=' * 94)
    for nm in ('__l2CostumeAreaOf', '__costumeToggle', '__l2LocalHitAll',
               '__l2HitInfo', '__L2_HITLIVE', '__l2IdleSet'):
        print('  %-22s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    # 逐区：中心点上装扮热区返回什么
    PROBE = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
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
        const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu,(cuy/2-pvy)*ppu));
        if(!(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height)) continue;
        const cx=rect.left+g.x, cy=rect.top+g.y;
        /* ① 装扮热区（产品出口，V 空间入参） */
        let ch=null;
        try{ if(typeof window.__costumeHitV==='function')
               ch=window.__costumeHitV(pvx,pvy); }catch(e){ ch='ERR'; }
        out.push({n:a.name, cx:Math.round(cx), cy:Math.round(cy),
                  costume:(ch&&ch.id)?String(ch.id):null, raw:ch});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(PROBE, 30)
    try:
        rows = json.loads(r)
    except Exception:
        print('  %s' % str(r)[:300])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    print('')
    print('  逐区中心点的装扮热区命中:')
    hitc = 0
    for row in rows:
        c = row.get('costume')
        if c:
            hitc += 1
        print('    %-16s (%s,%s)  costumeHit=%s'
              % (row['n'], row['cx'], row['cy'], c or '—'))
    print('')
    print('  ⇒ 中心点被装扮热区命中的区: %d / %d' % (hitc, len(rows)))
    print('  ⇒ 若命中 ⇒ 该区点击会走 costumeToggle（参数切换），**不播动作**')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())