#!/usr/bin/env python3
"""S682 摸清覆盖率上限：视口外区能否靠「遍历播所有动作」推进到视口内。

## 现状
```
S681：可测 78/365 = 21%，UNREACHABLE 9 单列
⇒ 覆盖率低是**唯一未达标项**
⇒ 大量区在静止态停在画布外（gx 达 -16677 / +8088 等）
⇒ 我只播了**该区自己的 action** 一次就判定能否进画面
```

## 假设（要验证）
```
也许该区要靠**别的动作**（非它自己的 action）才能进视口
⇒ 判据：遍历该模型**全部 motion 组**，每播一次看该区是否进视口
⇒ 若遍历全部组仍进不去 ⇒ 才是真正的 UNREACHABLE
```

## 代价控制
```
只对「视口外且目前判 UNREACHABLE/未达」的那批区做，
每模型最多试 12 个区 × 最多 8 个动作组 = 96 次播放（约 2-3 分钟/模型）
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
MODELS = ['ougen_8', 'aersasi_3', 'feiteliedadi_4']


def run_model(model, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's682_%s_%d' % (model, os.getpid()))
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + model],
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
        CT.kill_tree(proc.pid, profile=prof)
        return None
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=220)
    if not ok:
        CT.kill_tree(proc.pid, profile=prof)
        return None
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    # 全部 motion 组
    GROUPS = """(()=>{try{
      const m=window.__l2ModelRef();
      const d=(m.internalModel.motionManager.definitions)||{};
      return JSON.stringify(Object.keys(d));
    }catch(e){return 'ERR';}})()"""
    try:
        groups = json.loads(ev(GROUPS, 30))
    except Exception:
        groups = []

    # 全部区 + 静止态可见性
    GEO = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const out=[];
      for(const a of (im.settings.hitAreas||[])){
        const nm=String(a.Name);
        const idx=core.getDrawableIndex(a.Id);
        if(idx<0){ out.push({n:nm, err:'bad-idx'}); continue; }
        const p=core.getDrawableVertexPositions(idx);
        if(!p||!p.length){ out.push({n:nm, err:'no-pos'}); continue; }
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const vx=sx/n, vy=sy/n;
        const g=mdl.toGlobal(new PIXI.Point((vx+cux/2)*ppu,(cuy/2-vy)*ppu));
        const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
        let act=null;
        try{ const f=window.__l2ActionFor;
             if(typeof f==='function'){ const r=f(nm); if(r&&r.action) act=String(r.action); } }catch(e){}
        out.push({n:nm, vx:+vx.toFixed(3), vy:+vy.toFixed(3), inView:inView,
                  act:act, gx:Math.round(g.x), gy:Math.round(g.y)});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR';}})()"""

    g0 = json.loads(ev(GEO, 45))
    inv = [a for a in g0 if a.get('inView')]
    outv = [a for a in g0 if not a.get('inView') and not a.get('err')]

    # 已进视口的：记其 vx/vy（这是"可点位置"）
    reach = {a['n']: a['vx'] for a in inv}

    # 对视口外的：遍历动作组，看能否进视口
    tried = 0
    newly = 0
    per_area = []
    for a in outv[:12]:
        got = None
        # 先试它自己的 action，再试其他组（最多 8 个）
        cands = ([a['act']] if a.get('act') else []) + \
            [g for g in groups if g != a.get('act')][:8]
        for act in cands:
            if not act:
                continue
            ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
               % _j.dumps(str(act)), 25)
            time.sleep(0.9)
            rr = ev(GEO, 45)
            try:
                gg = json.loads(rr)
            except Exception:
                continue
            for b in gg:
                if b.get('n') == a['n'] and b.get('inView'):
                    got = (act, b['vx'], b['vy'])
                    break
            tried += 1
            if got:
                break
        if got:
            newly += 1
            reach[a['n']] = got[1]
            per_area.append((a['n'], '✅', got[0], got[1], got[2]))
        else:
            per_area.append((a['n'], '❌', None, a['gx'], a['gy']))

    return {'total': len(g0), 'static_inview': len(inv),
            'tested_outview': min(12, len(outv)),
            'newly_reached': newly, 'tried': tried,
            'groups': len(groups), 'per_area': per_area}


def main():
    port = 13100
    print('=' * 96)
    print('S682 覆盖率上限摸底：视口外区遍历动作能否进视口')
    print('=' * 96)
    for model in MODELS:
        print('')
        print('### %s' % model)
        sys.stdout.flush()
        d = run_model(model, port)
        port += 20
        if not d:
            print('  启动失败')
            continue
        print('  全部区 %d / 静止态在视口 %d (%d%%) / 试推进 %d 个 / 新进视口 %d'
              % (d['total'], d['static_inview'],
                 int(100.0 * d['static_inview'] / max(1, d['total'])),
                 d['tested_outview'], d['newly_reached']))
        print('  动作组数 %d，共试播 %d 次' % (d['groups'], d['tried']))
        for nm, flag, act, gx, gy in d['per_area']:
            print('    %s %-18s 靠 %-14s 进视口 (vx=%s)' % (flag, nm, act, gx))
    return 0


if __name__ == '__main__':
    sys.exit(main())