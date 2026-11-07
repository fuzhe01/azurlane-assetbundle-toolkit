#!/usr/bin/env python3
"""S675 解决覆盖率不足：视口外的判定区要「播对应动作让它进画面」再测。

## 审核判据 3 指出：覆盖率 45/365 = **12%** ⇒ 覆盖不足
```
原因：多数判定区的 drawable 在静止态被停在画布外（额几千 px）
      ⇒ 它们的顶点中心不在视口 ⇒ 我的探针直接跳过
⇒ 但真源语义：这些区在**播特定动作时**才随部件进画面（§51 / docs 已有取证）
⇒ 判据：不能只测"静止态可见的"，要**播动作后再测**
```

## 做法
```
① 对每个视口外的区：
   查它的 action（A 类）或所属动作 → 先播该动作 → 再算坐标 → 若进视口则点击测
   查不到 action（B 类）⇒ 试播它的 fallback_idle 或所有 idle 组之一
② 仍进不了视口 ⇒ 标 UNREACHABLE（明确记为"结构上点不到"），
   不算通过也不算失败，但必须在报告里单列
⇒ 这样覆盖率的分母变成「可测区数 = 视口内 + 播动作后进视口」
   而 UNREACHABLE 是**数据侧的客观事实**，不是我的测量缺陷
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


def main():
    """先做单模型（ougen_8）的推进式覆盖实验，验证方法可行再接多模型。"""
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    MODEL = 'ougen_8'
    port = 12500
    prof = os.path.join(ROOT, '.diag', 's675_%d' % os.getpid())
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S675 推进式覆盖实验（%s）' % MODEL)
    print('=' * 92)

    # 全部区 + 各自的 action（用产品出口）
    DATA = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const ha=(im.settings.hitAreas||[]).map(a=>String(a.Name));
      const out=[];
      for(const nm of ha){
        const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===nm);
        const idx=core.getDrawableIndex(a.Id);
        if(idx<0){ out.push({n:nm, err:'bad-idx'}); continue; }
        const p=core.getDrawableVertexPositions(idx);
        if(!p||!p.length){ out.push({n:nm, err:'no-pos'}); continue; }
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
        const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
        const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
        /* 该区的 action（产品出口） */
        let act=null;
        try{ const f=window.__l2ActionFor;
             if(typeof f==='function'){ const r=f(nm); if(r&&r.action) act=String(r.action); } }catch(e){}
        out.push({n:nm, idx:idx, inView:inView, act:act,
                  gx:Math.round(g.x), gy:Math.round(g.y)});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(DATA, 35)
    try:
        areas = json.loads(r)
    except Exception:
        print('  取数据失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3

    inv = [a for a in areas if a.get('inView')]
    out = [a for a in areas if not a.get('inView') and not a.get('err')]
    print('  全部 %d：视口内 %d / 视口外 %d' % (len(areas), len(inv), len(out)))
    withact = [a for a in out if a.get('act')]
    print('  视口外且有 action 的: %d' % len(withact))
    for a in withact[:24]:
        print('    %-18s act=%-14s gx=%-8s gy=%s' % (a['n'], a['act'], a['gx'], a['gy']))

    # 实验：播某动作，看对应区是否进视口
    print('')
    print('  实验：播动作后重算该区是否进视口')
    trials = withact[:8]
    got_in = 0
    for a in trials:
        ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
           % _j.dumps(a['act']), 25)
        time.sleep(1.4)
        ONE = """(()=>{try{
          const NM=%s;
          const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
          const core=im.coreModel, ppu=im.pixelsPerUnit;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
          const x=(im.settings.hitAreas||[]).find(z=>String(z.Name)===NM);
          const idx=core.getDrawableIndex(x.Id);
          const p=core.getDrawableVertexPositions(idx);
          if(!p||!p.length) return 'no-pos';
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
          return JSON.stringify({inView:(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height),
                                 gx:Math.round(g.x), gy:Math.round(g.y)});
        }catch(e){return 'ERR';}})()"""
        rr = ev(ONE % _j.dumps(a['n']), 25)
        try:
            d2 = json.loads(rr)
        except Exception:
            d2 = {}
        tag = '✅ 进视口' if d2.get('inView') else '仍不在'
        if d2.get('inView'):
            got_in += 1
        print('    播 %-14s → %-18s %s (gx=%s gy=%s)'
              % (a['act'], a['n'], tag, d2.get('gx'), d2.get('gy')))

    print('')
    print('  ⇒ 实验 %d 个，播动作后进视口 %d 个' % (len(trials), got_in))
    print('  ⇒ 若进视口比例高 ⇒ 推进式覆盖**方法可行**，可接到多模型验证')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())