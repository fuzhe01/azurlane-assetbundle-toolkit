#!/usr/bin/env python3
"""S652 修探针：**每次点击前重算坐标**（模型在呼吸中持续位移）。

## 决定性证据（S640 连跑两次）
```
第1次 TouchHead gx=688 gy=181
第2次 TouchHead gx=657 gy=211      ← 差 30px
⇒ 模型在呼吸/物理中持续摆动
⇒ 我 S640「先一次性算全部坐标 → 再循环点击」= **坐标全部过期**
⇒ 点空 ⇒ hitAll 空 ⇒ 播 idle ⇒ 10/10「不一致」是**探针假红**
⇒ 这与 S647（产品出口用新鲜坐标 9/10 命中）**完全矛盾** ⇒ 假红确认
```

## 修法
```
每个区：先回 idle → 等稳定 → **当场重算该区坐标** → 立刻点击（间隔 <50ms）
⇒ 坐标新鲜 ⇒ 命中有效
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
SID = '403037'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    want = {}
    for k, v in raw.items():
        if not isinstance(v, dict) or str(v.get('ship_skin_id')) != SID:
            continue
        at = v.get('action_trigger')
        if not (isinstance(at, dict) and at.get('type') == 2):
            continue
        act = at.get('action')
        draw = str(v.get('draw_able_name') or '')
        if act and draw:
            want[draw.lower()] = str(act)

    port = 12160
    prof = os.path.join(ROOT, '.diag', 's652_%d' % os.getpid())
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

    # 一次性取区名清单（只要名字，不含坐标）
    NAMES = """(()=>{try{
      const im=l2State.app.stage.children[0].internalModel, core=im.coreModel;
      return JSON.stringify((im.settings.hitAreas||[]).map(a=>{
        let idx=-1; try{idx=core.getDrawableIndex(a.Id);}catch(e){}
        return idx<0?null:{n:String(a.Name), idx:idx};
      }).filter(Boolean).map(x=>x.n));
    }catch(e){return 'ERR';}})()"""
    try:
        names = json.loads(ev(NAMES, 25))
    except Exception:
        print('取区名失败')
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    print('  区名 %d 个' % len(names))

    # 现场算单个区的坐标 + 是否在视口（每次调用都新鲜）
    ONE = """(()=>{try{
      const NM=%s;
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===NM);
      if(!a) return 'not-found';
      const idx=core.getDrawableIndex(a.Id);
      if(idx<0) return 'bad-idx';
      const p=core.getDrawableVertexPositions(idx);
      if(!p||!p.length) return 'no-pos';
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
      const pvx=sx/n, pvy=sy/n;
      const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu,(cuy/2-pvy)*ppu));
      const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
      return JSON.stringify({cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y),
                             gx:Math.round(g.x), gy:Math.round(g.y), inView:inView});
    }catch(e){return 'ERR:'+e.message;}})()"""

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
           "var st=(mgr&&mgr.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    print('')
    print('=' * 96)
    print('S652 每区**当场重算坐标后立刻点击**')
    print('=' * 96)
    res = []
    for nm in names:
        # 回 idle 并等稳定
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(1.0)
        # **当场算坐标**
        r = ev(ONE % _j.dumps(nm), 25)
        try:
            pos = json.loads(r)
        except Exception:
            continue
        if not isinstance(pos, dict) or not pos.get('inView'):
            continue
        # **立刻点击**（同一轮，间隔 <30ms）
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:31,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'ok';}catch(err){return 'ERR';}})()"
           % (pos['cx'], pos['cy']), 25)
        time.sleep(1.2)
        got = ev(GRP, 20)
        exp = want.get(str(nm).lower())
        res.append((nm, exp, got, pos['gx'], pos['gy']))

    print('  视口内并点击了 %d 个' % len(res))
    print('')
    table = []
    for nm, exp, got, gx, gy in res:
        if exp is None:
            verdict = '（真源无 action，不应播动作）'
        elif str(exp).lower() == str(got).lower():
            verdict = '✅ 播对'
        else:
            verdict = '❌ 播错'
        table.append((nm, exp, got, gx, gy, verdict))
        print('    %-16s 真源=%-14r 实际=%-14r  %s' % (nm, exp, got, verdict))
    print('')
    okd = sum(1 for x in table if x[5] == '✅ 播对')
    bad = sum(1 for x in table if x[5] == '❌ 播错')
    na = sum(1 for x in table if '真源无' in x[5])
    print('  ⇒ 播对 %d / 播错 %d / 无 action %d' % (okd, bad, na))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())