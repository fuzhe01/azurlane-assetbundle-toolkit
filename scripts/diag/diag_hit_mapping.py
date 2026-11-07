#!/usr/bin/env python3
"""S642 用产品自己的出口验证：点击区中心时 `hitAll` 返回什么。

## 关键
```
`hitAt(pv.x,pv.y)` 用 V 空间；`P2V` 把 stage 像素转回 V 空间
⇒ 我的探针点了「区中心的 stage 坐标」，产品会转回 V 空间再 hitAll
⇒ 若该点 hitAll **返回空** ⇒ 产品走"空点击"分支 ⇒ 播 idle（现象吻合）
⇒ 若返回非空但选了别的区 ⇒ 是「idx 最大者胜」导致的抢占（真源行为，不算错）
```

## 判据（用产品出口，不自己复算）
```
`__L2_HITALL(pvx, pvy)` 返回候选集合
  空 ⇒ 几何判定问题（P2V 或 geomOf）
  非空 ⇒ 看集合内容，判断是否被更高 idx 的区抢占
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

    port = 12080
    prof = os.path.join(ROOT, '.diag', 's642_%d' % os.getpid())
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

    # 对每个判定区：算 V 空间中心，再问产品的 __L2_HITALL / __L2_HIT
    PLAN = """(()=>{try{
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
        const gx=mdl.x+(pvx+cux/2)*ppu*sc, gy=mdl.y+(cuy/2-pvy)*ppu*sc;
        const inView=(gx>=0&&gx<=rect.width&&gy>=0&&gy<=rect.height);
        /* 产品的两个出口（V 空间入参） */
        const all=(typeof window.__L2_HITALL==='function')
          ? (window.__L2_HITALL(pvx,pvy)||[]) : null;
        const one=(typeof window.__L2_HIT==='function')
          ? window.__L2_HIT(pvx,pvy) : null;
        out.push({n:a.name, idx:a.idx, pvx:+pvx.toFixed(3), pvy:+pvy.toFixed(3),
                  gx:Math.round(gx), gy:Math.round(gy), inView:inView,
                  hitAll:all, hitOne:one});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(PLAN, 30)
    try:
        plan = json.loads(r)
    except Exception:
        print('  失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3

    print('')
    print('=' * 96)
    print('S642 每个区中心点的 __L2_HITALL / __L2_HIT')
    print('=' * 96)
    inv = [p for p in plan if p.get('inView')]
    print('  视口内 %d 个：' % len(inv))
    for p in inv:
        all_ = p.get('hitAll')
        print('    %-16s idx=%-5s pv=(%s,%s)  hitAll=%-28s hitOne=%r'
              % (p['n'], p['idx'], p['pvx'], p['pvy'],
                 json.dumps(all_, ensure_ascii=False)[:28], p.get('hitOne')))

    print('')
    print('  === 关键分析 ===')
    empty = [p['n'] for p in inv if not p.get('hitAll')]
    self_hit = [p['n'] for p in inv if p.get('hitOne') == p['n']]
    stolen = [p for p in inv if p.get('hitAll') and p.get('hitOne') != p['n']]
    print('    ① hitAll 为空（点了没命中任何区）: %d 个 %s' % (len(empty), empty))
    print('    ② 命中自己（正确）: %d 个' % len(self_hit))
    print('    ③ 被别的区抢占（真源 idx 最大者胜）: %d 个' % len(stolen))
    for p in stolen:
        print('       %-16s idx=%-5s → 实选 %-16r 候选=%s'
              % (p['n'], p['idx'], p.get('hitOne'),
                 json.dumps(p.get('hitAll'), ensure_ascii=False)[:40]))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())