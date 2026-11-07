#!/usr/bin/env python3
"""S640 测**真实点击路径**（物理 pointer 事件走 onUp/hitAt），而不是 `__l2FireTrigger`。

## 为什么必须换路径
```
S639：用 `__l2FireTrigger(draw)` 逐区测 ⇒ **28/28 全部播对**
⇒ 但用户是**真实点击画面**，走的是 hitAt → onUp → 派发
⇒ 两条路径可能不同：fireTrigger 直接按区名播；
   onUp 要走「装扮优先 / 动作区 / 拖拽」多分支判定
⇒ 必须用真实 pointer 事件测
```

## 判据
```
对每个「视口内」的判定区：
  ① 算它的 stage 中心坐标（产品同款公式）
  ② 发 pointerdown + pointerup（wrap 与 window 都发，与产品监听一致）
  ③ 读 currentGroup，与真源 action 对比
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
            want[draw] = str(act)

    port = 12060
    prof = os.path.join(ROOT, '.diag', 's640_%d' % os.getpid())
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

    # 一次取全部区名 + 坐标（产品同款公式）
    PLAN = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const ts=(vx,vy)=>[mdl.x+(vx+cux/2)*ppu*sc, mdl.y+(cuy/2-vy)*ppu*sc];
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
        const g=ts(sx/n, sy/n);
        const inx=(g[0]>=0&&g[0]<=rect.width), iny=(g[1]>=0&&g[1]<=rect.height);
        out.push({n:a.name, x:Math.round(rect.left+g[0]), y:Math.round(rect.top+g[1]),
                  gx:Math.round(g[0]), gy:Math.round(g[1]), inView:(inx&&iny)});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(PLAN, 30)
    try:
        plan = json.loads(r)
    except Exception:
        print('  取坐标失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    inv = [p for p in plan if p.get('inView')]
    print('\n  判定区 %d 个，视口内 **%d** 个' % (len(plan), len(inv)))
    print('  视口内清单:')
    for p in inv:
        print('    %-18s gx=%-5s gy=%-5s  (px %s,%s)'
              % (p['n'], p['gx'], p['gy'], p['x'], p['y']))

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
           "var st=(mgr&&mgr.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    print('')
    print('=' * 94)
    print('S640 真实 pointer 点击 → 实际播放组 vs 真源期望')
    print('=' * 94)

    res = []
    for p in inv:
        draw = p['n']
        exp = want.get(draw) or want.get(draw.lower()) or None
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.9)
        # 真实点击：pointerdown 在 wrap，pointerup 在 window（与产品监听一致）
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:21,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'sent';}catch(err){return 'ERR:'+err.message;}})()"
           % (p['x'], p['y']), 25)
        time.sleep(1.1)
        got = ev(GRP, 20)
        res.append((draw, exp, got, p['gx'], p['gy']))

    bad = [x for x in res if (x[1] is None) or (str(x[1]).lower() != str(x[2]).lower())]
    print('  对比 %d 个视口内区：一致 %d，**不一致 %d**'
          % (len(res), len(res) - len(bad), len(bad)))
    print('')
    if bad:
        print('  === 不一致 ===')
        for draw, exp, got, gx, gy in bad:
            print('    %-18s 真源=%-14r 实际=%-14r  (gx=%s gy=%s)'
                  % (draw, exp, got, gx, gy))
    print('')
    print('  === 一致 ===')
    for draw, exp, got, gx, gy in res:
        if exp is not None and str(exp).lower() == str(got).lower():
            print('    %-18s → %s' % (draw, exp))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())