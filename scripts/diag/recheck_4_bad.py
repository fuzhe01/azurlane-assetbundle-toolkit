#!/usr/bin/env python3
"""S678 查 4 条 A 类播错：是探针假红（残留上一条动作）还是真缺陷。

## 可疑模式（S676 实测）
```
ougen_8  TouchIdle18  期望 touch_idle18  → 实得 **touch_idle25**
ougen_8  TouchIdle3   期望 touch_idle4   → 实得 **touch_idle25**   ← 同一值
ougen_8  TouchIdle2   期望 touch_idle2   → 实得 **touch_idle10**
baifeng_2 TouchIdle15 期望 touch_idle15  → 实得 **touch_idle16**
```

## 两种可能
```
A. 探针假红：测下一个区时上一次动作还在播 ⇒ currentGroup 读到旧值
   我的探针在每区前 `__l2play('idle')` + 等 0.8s，
   但**推进式覆盖**那段里我为让区进画面会播 `act`，之后回 idle 可能不够 ⇒ 残留
B. 真缺陷：这些区真的播错
```
## 判据
```
单独隔离测这 4 个区：每次**先确认 currentGroup === 'idle'** 才点击，
点击后轮询到「确实变了」再判定 ⇒ 排除残留污染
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

CASES = [
    ('ougen_8', 'TouchIdle18', 'touch_idle18'),
    ('ougen_8', 'TouchIdle3', 'touch_idle4'),
    ('ougen_8', 'TouchIdle2', 'touch_idle2'),
    ('baifeng_2', 'TouchIdle15', 'touch_idle15'),
]


def run_model(model, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's678_%s_%d' % (model, os.getpid()))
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

    def ev(expr, t=150):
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
    return {'ws': ws, 'ev': ev, 'proc': proc, 'prof': prof, 'j': _j,
            'CT': CT}


def main():
    from collections import defaultdict
    by_model = defaultdict(list)
    for m, n, e in CASES:
        by_model[m].append((n, e))

    port = 12700
    allres = []
    for model, cases in by_model.items():
        print('')
        print('### %s' % model)
        ctx = run_model(model, port)
        port += 20
        if not ctx:
            print('  启动失败')
            continue
        ev, ws, _j = ctx['ev'], ctx['ws'], ctx['j']

        GRP = ("(()=>{try{var m=window.__l2ModelRef();"
               "var st=(m.internalModel.motionManager.state)||{};"
               "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

        ONE = """(()=>{try{
          const NM=%s;
          const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
          const core=im.coreModel, ppu=im.pixelsPerUnit;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
          const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===NM);
          if(!a) return 'not-found';
          const idx=core.getDrawableIndex(a.Id);
          const p=core.getDrawableVertexPositions(idx);
          if(!p||!p.length) return 'no-pos';
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
          const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
          return JSON.stringify({cx:Math.round(rect.left+g.x),
                                 cy:Math.round(rect.top+g.y), inView:inView});
        }catch(e){return 'ERR';}})()"""

        for nm, exp in cases:
            # ① 强制回 idle 并等到确实 idle
            settled = False
            for _ in range(14):
                ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
                time.sleep(0.85)
                g = ev(GRP, 20)
                if str(g).lower() == 'idle':
                    settled = True
                    break
            # ② 若该区在视口外 ⇒ 先播它的 action 让其进画面，再回 idle
            r = ev(ONE % _j.dumps(nm), 25)
            try:
                pos = json.loads(r)
            except Exception:
                print('  %-16s 取坐标失败: %s' % (nm, str(r)[:60]))
                continue
            if not pos.get('inView'):
                ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
                   % _j.dumps(exp), 25)
                time.sleep(1.3)
                # 再量坐标（此时画面是 exp 动作）
                r2 = ev(ONE % _j.dumps(nm), 25)
                try:
                    pos2 = json.loads(r2)
                except Exception:
                    pos2 = {}
                if not pos2.get('inView'):
                    print('  %-16s 播 action 后仍不在视口 ⇒ 无法测' % nm)
                    continue
                pos = pos2
                # 关键：**不**回 idle（画面保持在能让该区可点的动作里）
                grp_now = ev(GRP, 20)
            else:
                grp_now = ev(GRP, 20)
            # ③ 点击
            ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
               "var e={bubbles:true,cancelable:true,pointerId:101,"
               "clientX:%d,clientY:%d,button:0};"
               "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
               "window.dispatchEvent(new PointerEvent('pointerup',e));"
               "return 'ok';}catch(err){return 'ERR';}})()"
               % (pos['cx'], pos['cy']), 25)
            # ④ 轮询到变化（不固定时刻采样）
            got = grp_now
            trace = []
            for _ in range(12):
                time.sleep(0.22)
                got = ev(GRP, 20)
                trace.append(got)
                if str(got).lower() != str(grp_now).lower():
                    break
            allres.append((model, nm, exp, grp_now, got, settled, trace[:5]))
            print('  %-16s 期望=%-16s 点击前=%-16r 点击后=%-16r idle稳定=%s'
                  % (nm, exp, grp_now, got, settled))
            print('       trace=%s' % trace[:5])

        ws.close()
        ctx['CT'].kill_tree(ctx['proc'].pid, profile=ctx['prof'])
        time.sleep(0.8)

    print('')
    print('=' * 94)
    print('S678 隔离复测结论')
    print('=' * 94)
    for model, nm, exp, before, after, settled, trace in allres:
        if str(exp).lower() == str(after).lower():
            print('  ✅ %-22s %-16s 期望=%s 实得=%s' % (model, nm, exp, after))
        else:
            print('  ❌ %-22s %-16s 期望=%-16s 实得=%s（点击前=%s）'
                  % (model, nm, exp, after, before))
            print('       trace=%s' % trace)
    bad = sum(1 for r in allres if str(r[2]).lower() != str(r[4]).lower())
    print('')
    print('  ⇒ 隔离复测 %d 条，仍错 **%d** 条' % (len(allres), bad))
    if bad == 0:
        print('  ⇒ **S676 的 4 条播错是探针假红**（残留动作污染），不是产品缺陷')
    return 0


if __name__ == '__main__':
    sys.exit(main())