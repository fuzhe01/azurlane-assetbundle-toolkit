#!/usr/bin/env python3
"""S693 aersasi_3 的 TouchHead/Special 缩小 60% 后仍差 17~23px ⇒ 找临界缩放。

## 决定性（S692）
```
wrap 1049x779  ppu=266.67  scale=0.1237  画布单位 30x20.4
mdl.getBounds = [30, 53, 1019, 726]   ← 模型本身在视口内（30..1019 vs 0..1049）

TouchHead    gx=-379.5  超界 379.5 px
TouchBody    gx=-112.1  超界 112.1 px
TouchSpecial gx=-387.6  超界 387.6 px

缩小到 60%（scale 0.1237→0.0742）后：
  TouchBody    gx=142.5   ✅ 进视口
  TouchHead    gx=-17.9   仍差 17.9 px
  TouchSpecial gx=-22.8   仍差 22.8 px
⇒ **只差一点点** ⇒ 需要找到临界缩放比
```

## 本脚本
```
扫 scale 系数 0.60 / 0.50 / 0.45 / 0.40 / 0.35 / 0.30
每个系数下数「有多少个 hitarea 进视口」
⇒ 得到「缩放 → 覆盖数」曲线，判断是否存在一个可用的取景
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

    port = 13340
    prof = os.path.join(ROOT, '.diag', 's693_%d' % os.getpid())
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

    # 记录原始 scale/x/y 以便还原
    ORIG = """(()=>{try{
      const mdl=l2State.app.stage.children[0];
      window.__orig693={sc:mdl.scale.x, x:mdl.x, y:mdl.y};
      return JSON.stringify(window.__orig693);
    }catch(e){return 'ERR';}})()"""
    print('  原始变换:', ev(ORIG, 25))

    SCAN = """(()=>{try{
      const K=%s;
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap');
      const W=wrap.clientWidth, H=wrap.clientHeight;
      const o=window.__orig693;
      mdl.scale.set(o.sc*K);
      mdl.x = W/2 - (cux/2)*ppu*mdl.scale.x;
      mdl.y = H/2 - (cuy/2)*ppu*mdl.scale.x;
      let nIn=0, nOut=0, tot=0;
      const inn=[];
      for(const a of (im.settings.hitAreas||[])){
        const idx=core.getDrawableIndex(a.Id);
        if(idx<0) continue;
        const p=core.getDrawableVertexPositions(idx);
        if(!p||!p.length) continue;
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
        tot++;
        if(g.x>=0&&g.x<=W&&g.y>=0&&g.y<=H){ nIn++; if(inn.length<8) inn.push(String(a.Name)); }
        else nOut++;
      }
      return JSON.stringify({K:K, sc:+mdl.scale.x.toFixed(4),
        inView:nIn, outView:nOut, total:tot,
        rate:+(100.0*nIn/Math.max(1,tot)).toFixed(1), sample:inn});
    }catch(e){return 'ERR:'+e.message;}})()"""

    print('')
    print('=' * 96)
    print('S693 缩放系数 → 视口内 hitarea 数（%s，共 67 个）' % MODEL)
    print('=' * 96)
    print('  %-8s %-10s %-8s %-8s %-8s %s'
          % ('系数K', 'scale', '视口内', '视口外', '覆盖率', '样例'))
    rows = []
    for K in ('1.0', '0.8', '0.6', '0.5', '0.45', '0.4', '0.35', '0.3', '0.25'):
        r = ev(SCAN % K, 45)
        try:
            d = json.loads(r)
        except Exception:
            print('  K=%s  ✗ %s' % (K, str(r)[:50]))
            continue
        rows.append(d)
        print('  %-8s %-10s %-8s %-8s %-8s %s'
              % (d['K'], d['sc'], d['inView'], d['outView'],
                 '%s%%' % d['rate'], ','.join(d['sample'][:4])))

    # 还原
    RESTORE = """(()=>{try{
      const mdl=l2State.app.stage.children[0];
      const o=window.__orig693;
      mdl.scale.set(o.sc); mdl.x=o.x; mdl.y=o.y;
      return 'restored';
    }catch(e){return 'ERR';}})()"""
    print('')
    print('  还原:', ev(RESTORE, 25))

    if rows:
        best = max(rows, key=lambda x: x['inView'])
        print('')
        print('=' * 96)
        print('  ⇒ 最佳系数 K=%s（scale=%s）⇒ 视口内 **%d/%d = %s%%**'
              % (best['K'], best['sc'], best['inView'], best['total'], best['rate']))
        if best['inView'] <= 3:
            print('  ⇒ 即使缩到最小，覆盖仍极低 ⇒ **确认结构性不可达** ✅')
        else:
            print('  ⇒ 缩小可显著提升覆盖 ⇒ **原覆盖率低部分是取景问题**')
        print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())