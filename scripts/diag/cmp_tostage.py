#!/usr/bin/env python3
"""S646 验证 `toStage`（手工近似）与 `mdl.toLocal`（PIXI 矩阵）是否等价。

## 为什么这是关键
```
我 S640 的点击坐标用 toStage（手工公式）：
    gx = mdl.x + (pvx + cux/2) * ppu * sc
产品 localHit 用 PIXI：
    lp = mdl.toLocal(new PIXI.Point(cx - r.left, cy - r.top))
    ⇒ 走 PIXI 变换矩阵（含 anchor / pivot / 可能的缩放中心）
⇒ 若两者不等价 ⇒ **我传的坐标经产品 toLocal 后落在别处** ⇒ hitAll 空 ⇒ 播 idle
⇒ 与 S640 现象（10/10 播 idle）完全吻合
```

## 判据
```
对同一个 V 坐标：
  ① toStage 手工值
  ② 反解：先 toLocal 求 canvas 坐标，再 toGlobal 回来
⇒ 两者差 > 1px ⇒ 不等价 ⇒ 我的探针算错（产品是对的）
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

    port = 12100
    prof = os.path.join(ROOT, '.diag', 's646_%d' % os.getpid())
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

    CMP = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const wrap=document.getElementById('l2wrap');
      const ha=(im.settings.hitAreas||[]).map(a=>{
        let idx=-1; try{idx=core.getDrawableIndex(a.Id);}catch(e){}
        return idx<0?null:{name:String(a.Name), idx:idx};
      }).filter(Boolean);
      const out=[];
      for(const a of ha.slice(0,6)){
        const p=core.getDrawableVertexPositions(a.idx);
        if(!p||!p.length) continue;
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const pvx=sx/n, pvy=sy/n;
        /* ① 手工 toStage（我 S640 用的公式） */
        const manual=[mdl.x+(pvx+cux/2)*ppu*sc, mdl.y+(cuy/2-pvy)*ppu*sc];
        /* ② PIXI 官方：V→P(px) → toGlobal */
        const g2=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu, (cuy/2-pvy)*ppu));
        out.push({n:a.name, manual:[+manual[0].toFixed(1),+manual[1].toFixed(1)],
                  pixi:[+g2.x.toFixed(1),+g2.y.toFixed(1)],
                  d:[+(g2.x-manual[0]).toFixed(1), +(g2.y-manual[1]).toFixed(1)]});
      }
      /* 模型自身变换属性 */
      const info={x:+mdl.x.toFixed(2), y:+mdl.y.toFixed(2),
        scale:[+mdl.scale.x.toFixed(4),+mdl.scale.y.toFixed(4)],
        anchor:[mdl.anchor?+mdl.anchor.x.toFixed(3):null,
                mdl.anchor?+mdl.anchor.y.toFixed(3):null],
        pivot:[+mdl.pivot.x.toFixed(2),+mdl.pivot.y.toFixed(2)],
        rot:+mdl.rotation.toFixed(4)};
      return JSON.stringify({info:info, rows:out});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(CMP, 30)
    print('')
    print('=' * 92)
    print('S646 toStage（手工） vs toGlobal（PIXI 矩阵）')
    print('=' * 92)
    try:
        d = json.loads(r)
    except Exception:
        print('  %s' % str(r)[:300])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    print('  模型变换: %s' % json.dumps(d.get('info')))
    print('')
    print('  %-16s %-22s %-22s %s' % ('区名', '手工 toStage', 'PIXI toGlobal', '差(px)'))
    bad = 0
    for row in d.get('rows') or []:
        dd = row.get('d') or [0, 0]
        flag = '' if (abs(dd[0]) < 1 and abs(dd[1]) < 1) else '  ⚠️'
        if flag:
            bad += 1
        print('  %-16s %-22s %-22s %s%s'
              % (row['n'], str(row['manual']), str(row['pixi']), dd, flag))
    print('')
    print('  ⇒ 差异 > 1px 的区: %d 个' % bad)
    if bad:
        print('  ⇒ **我的手工公式与 PIXI 不等价** ⇒ 探针坐标错 ⇒ 产品是对的')
    else:
        print('  ⇒ 两者等价 ⇒ 坐标没有问题，需查别处')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())