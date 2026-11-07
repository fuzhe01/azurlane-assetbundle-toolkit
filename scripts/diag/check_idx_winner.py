#!/usr/bin/env python3
"""S679 校正判据：真源是「下标最大者胜」，不是「该区自己的 action」。

## 决定性（S678 隔离复测）
```
TouchIdle18 期望 touch_idle18  点击前='touch_idle18'  点击后='touch_idle25'
TouchIdle3  期望 touch_idle4   点击前='touch_idle4'   点击后='touch_idle25'
TouchIdle2  期望 touch_idle2   点击前='touch_idle2'   点击后='touch_idle25'
baifeng TouchIdle15            点击前='touch_idle15'  点击后='touch_idle16'
⇒ **点击前是我为"让其进画面"播的 exp**（所以等于期望）
⇒ **点击后播的是另一个区的动作**
⇒ 说明那个坐标上**有 idx 更大的区**在覆盖
```

## 真源语义（docs 已取证 §217）
```
GetDragPart() 反汇编：
  lea ecx,[rax+1] / cmp r13d,ecx / cmovg ecx,r13d / cmovns r13d,ecx
⇒ 遍历 hitResults，对每个在 DragParts 里找下标，**取最大值**；idx=-1 跳过
⇒ **下标最大者胜**（后注册的换装/互动区赢，标准三区输）
```

## ⇒ 我的判据错了
```
❌ 旧判据：点该区中心 ⇒ 必须播**该区自己的** action
✅ 正确判据：点该区中心 ⇒ 必须播 **hitAll(该点) 里 idx 最大者** 对应的 action
   （若 idx 最大者就是该区自己 ⇒ 播它自己的；若被更高 idx 的区覆盖 ⇒ 播那个区的）
⇒ 两者都是"真源正确行为"，前者只是后者的特例
```

## 本脚本
```
对 4 条"播错"逐条查：
  ① 该点的 hitAll 候选集合（含各自 idx）
  ② 实播的组属于哪个候选区
  ③ 实播组的区是否就是 idx 最大者
⇒ 若"是" ⇒ **产品正确，我的判据错**
⇒ 若"否" ⇒ 真缺陷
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
    ('ougen_8', 'TouchIdle18', 'touch_idle18', 'touch_idle25'),
    ('ougen_8', 'TouchIdle3', 'touch_idle4', 'touch_idle25'),
    ('ougen_8', 'TouchIdle2', 'touch_idle2', 'touch_idle25'),
    ('baifeng_2', 'TouchIdle15', 'touch_idle15', 'touch_idle16'),
]


def run_model(model, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's679_%s_%d' % (model, os.getpid()))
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
    for c in CASES:
        by_model[c[0]].append(c)

    port = 12800
    print('=' * 98)
    print('S679 校正判据：点该区中心后实播组 = hitAll 里 idx 最大者的 action？')
    print('=' * 98)
    verdicts = []
    for model, cases in by_model.items():
        print('')
        print('### %s' % model)
        ctx = run_model(model, port)
        port += 20
        if not ctx:
            print('  启动失败')
            continue
        ev, _j = ctx['ev'], ctx['j']

        GRP = ("(()=>{try{var m=window.__l2ModelRef();"
               "var st=(m.internalModel.motionManager.state)||{};"
               "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

        # 该区中心 → V 空间坐标 + hitAll（产品出口，同源）
        DIAG = """(()=>{try{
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
          const pvx=sx/n, pvy=sy/n;
          const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu,(cuy/2-pvy)*ppu));
          const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
          /* 产品出口：该点的全部候选（含 idx） */
          let all=null, one=null;
          try{ if(typeof window.__L2_HITALL==='function')
                 all=window.__L2_HITALL(pvx,pvy); }catch(e){}
          try{ if(typeof window.__L2_HIT==='function')
                 one=window.__L2_HIT(pvx,pvy); }catch(e){}
          /* 每个候选区的 idx 与其 action */
          const cands=[];
          if(all){
            for(const cn of all){
              const ca=(im.settings.hitAreas||[]).find(x=>String(x.Name)===cn);
              let cidx=-1; try{ cidx=core.getDrawableIndex(ca.Id); }catch(e){}
              let cact=null;
              try{ const f=window.__l2ActionFor;
                   if(typeof f==='function'){ const r=f(cn); if(r&&r.action)
                       cact=String(r.action); } }catch(e){}
              cands.push({n:cn, idx:cidx, act:cact});
            }
          }
          return JSON.stringify({nm:NM, idx:idx, pvx:+pvx.toFixed(3),
            pvy:+pvy.toFixed(3), cx:Math.round(rect.left+g.x),
            cy:Math.round(rect.top+g.y), inView:inView,
            hitAll:all, hitOne:one, cands:cands});
        }catch(e){return 'ERR:'+e.message;}})()"""

        for nm, exp, _observed in [(c[1], c[2], c[3]) for c in cases]:
            ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
            time.sleep(0.9)
            r = ev(DIAG % _j.dumps(nm), 30)
            try:
                d = json.loads(r)
            except Exception:
                print('  %-16s 诊断失败: %s' % (nm, str(r)[:60]))
                continue
            if not d.get('inView'):
                # 播 exp 让其进画面
                ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
                   % _j.dumps(exp), 25)
                time.sleep(1.3)
                r = ev(DIAG % _j.dumps(nm), 30)
                try:
                    d = json.loads(r)
                except Exception:
                    continue
            alls = d.get('hitAll') or []
            cands = d.get('cands') or []
            one = d.get('hitOne')
            # idx 最大者
            top = max(cands, key=lambda x: x.get('idx', -1)) if cands else None
            print('  %-16s idx=%-5s 该处 hitAll=%s'
                  % (nm, d.get('idx'), json.dumps(alls, ensure_ascii=False)))
            print('      hitOne(产品选定)=%r' % one)
            for c in cands:
                print('        候选 %-16s idx=%-5s act=%r' % (c['n'], c['idx'], c['act']))
            if top:
                print('      ⇒ idx 最大者 = %s（idx=%s, act=%r）'
                      % (top['n'], top['idx'], top['act']))
                verdict = 'idx最大者胜 ⇒ 产品正确（我的判据错）' \
                    if str(top['act']).lower() == str(_observed).lower() \
                    else 'idx最大者 act 与实播不同 ⇒ **疑似真缺陷**'
                print('      ⇒ 实播=%r  %s' % (_observed, verdict))
                verdicts.append((model, nm, exp, top['n'], top['act'],
                                 _observed, verdict))
            else:
                print('      ⇒ hitAll 为空 ⇒ 该点无候选')
                verdicts.append((model, nm, exp, None, None, _observed,
                                 'hitAll 空'))

        ctx['ws'].close()
        ctx['CT'].kill_tree(ctx['proc'].pid, profile=ctx['prof'])
        time.sleep(0.8)

    print('')
    print('=' * 98)
    print('结论')
    print('=' * 98)
    for model, nm, exp, topn, topact, obs, verd in verdicts:
        print('  %-16s %-16s 期望=%-14s idx最大者=%-16s(%-12r) 实播=%-14r  %s'
              % (model, nm, exp, str(topn), topact, obs, verd))
    ok = all('产品正确' in v[6] for v in verdicts)
    print('')
    print('  ⇒ **%s**' % ('4 条全部是「我的判据错」，产品行为正确 ✅' if ok
                          else '存在真缺陷，需修 ❌'))
    return 0


if __name__ == '__main__':
    sys.exit(main())