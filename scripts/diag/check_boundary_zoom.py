#!/usr/bin/env python3
"""S692 aersasi_3 的 TouchHead/Body/Special 只差一点在视口外 —— 是阈值还是真不可达？

## 决定性（S691）
```
aersasi_3：67 个区各指向**不同 drawable**（共用 0 组）⇒ 审核的"重复标记"假设**不成立**

但发现：
  TouchHead    idx=1221  vx=**-27.79**
  TouchBody    idx=1220  vx=**-19.68**
  TouchSpecial idx=1219  vx=**-28.04**
模型宽约 28 画布单位（ppu 280 × scale ~0.11 ≈ 880 px）
⇒ 这些 vx 只比模型宽度**小一点点**，不是 15000 那种离谱值
⇒ **可能是"刚好越过视口边界"，而不是"结构性停放"**
```

## 要查
```
① 这三个区的 stage 坐标 (gx, gy)、wrap 尺寸、以及 gx 超出多少 px
② 模型本身的 stage 包围盒（mdl.getBounds()）
③ 若只是超出几 px ⇒ 试试「缩放到能容纳全模型」后是否进视口
   ⇒ 若进 ⇒ 是**取景/缩放**问题，不是数据问题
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13320
    prof = os.path.join(ROOT, '.diag', 's692_%d' % os.getpid())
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

    def ev(expr, t=180):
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

    D = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const wrap=document.getElementById('l2wrap');
      const W=wrap.clientWidth, H=wrap.clientHeight;
      let mb=null;
      try{ const b=mdl.getBounds(); mb=[+b.x.toFixed(0),+b.y.toFixed(0),
            +(b.x+b.width).toFixed(0),+(b.y+b.height).toFixed(0)]; }catch(e){}
      const rows=[];
      for(const nm of ['TouchHead','TouchBody','TouchSpecial']){
        const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===nm);
        if(!a){ rows.push({n:nm, err:'not-found'}); continue; }
        const idx=core.getDrawableIndex(a.Id);
        const p=core.getDrawableVertexPositions(idx);
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const vx=sx/n, vy=sy/n;
        const g=mdl.toGlobal(new PIXI.Point((vx+cux/2)*ppu,(cuy/2-vy)*ppu));
        rows.push({n:nm, vx:+vx.toFixed(2), vy:+vy.toFixed(2),
                   gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
                   overX:+(g.x<0? -g.x : (g.x>W? g.x-W : 0)).toFixed(1),
                   overY:+(g.y<0? -g.y : (g.y>H? g.y-H : 0)).toFixed(1)});
      }
      return JSON.stringify({W:W, H:H, ppu:ppu, sc:+sc.toFixed(4),
        cux:+cux.toFixed(1), cuy:+cuy.toFixed(1),
        mdlXY:[+mdl.x.toFixed(1),+mdl.y.toFixed(1)], mdlBounds:mb, rows:rows});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(D, 45)
    print('')
    print('=' * 92)
    print('S692 边界分析')
    print('=' * 92)
    try:
        d = json.loads(r)
    except Exception:
        print('  %s' % str(r)[:300])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    print('  wrap %sx%s  ppu=%s  scale=%s  画布单位=%sx%s'
          % (d['W'], d['H'], d['ppu'], d['sc'], d['cux'], d['cuy']))
    print('  mdl.x/y = %s   mdl.getBounds = %s' % (d['mdlXY'], d['mdlBounds']))
    print('')
    print('  %-14s %-10s %-10s %-8s %-8s %s' % ('区', 'gx', 'gy', '超X px', '超Y px', '判定'))
    for row in d['rows']:
        if row.get('err'):
            print('  %-14s %s' % (row['n'], row['err']))
            continue
        ox, oy = row['overX'], row['overY']
        tag = '视口内' if (ox == 0 and oy == 0) else '越界 %.1f px' % max(ox, oy)
        print('  %-14s %-10s %-10s %-8s %-8s %s'
              % (row['n'], row['gx'], row['gy'], ox, oy, tag))

    # 试缩放到能容纳全模型
    print('')
    print('  试：把模型缩小到全模型可见，再看这三个区是否进视口')
    print('  缩小前 scale =', d['sc'])
    SC = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap');
      const W=wrap.clientWidth, H=wrap.clientHeight;
      mdl.scale.set(mdl.scale.x*0.60);
      mdl.x = W/2 - (cux/2)*ppu*mdl.scale.x;
      mdl.y = H/2 - (cuy/2)*ppu*mdl.scale.x;
      const rows=[];
      for(const nm of ['TouchHead','TouchBody','TouchSpecial']){
        const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===nm);
        const idx=core.getDrawableIndex(a.Id);
        const p=core.getDrawableVertexPositions(idx);
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
        rows.push({n:nm, gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
                   inView:(g.x>=0&&g.x<=W&&g.y>=0&&g.y<=H)});
      }
      return JSON.stringify({sc:+mdl.scale.x.toFixed(4), rows:rows});
    }catch(e){return 'ERR';}})()"""
    r2 = ev(SC, 45)
    try:
        d2 = json.loads(r2)
    except Exception:
        d2 = {}
    print('  缩小后 scale =', d2.get('sc'))
    for row in (d2.get('rows') or []):
        print('    %-14s gx=%-10s gy=%-10s %s'
              % (row['n'], row['gx'], row['gy'],
                 '✅ 进视口' if row['inView'] else '仍不在'))
    inv2 = sum(1 for row in (d2.get('rows') or []) if row['inView'])
    print('')
    print('  ⇒ 缩小后 3 个中进视口 %d 个' % inv2)
    if inv2 >= 2:
        print('  ⇒ **这是取景/缩放问题，不是数据不可达** ✅')
        print('     ⇒ 覆盖率应该用「缩放到全模型可见」测得，而不是默认取景')
    else:
        print('  ⇒ 缩小后仍不进 ⇒ 确认结构性停放')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())