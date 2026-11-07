#!/usr/bin/env python3
"""S681 校正 A 类判据为真源语义「下标最大者胜」，并重跑多模型验证。

## 决定性（S678/S679/S680 隔离取证，4 条逐条查清）
```
ougen_8 TouchIdle18  该点 hitAll=[TouchIdle18(717), TouchIdle25(834), TouchIdle3(703)]
                      idx 最大=TouchIdle25 ⇒ 实播 touch_idle25 ✅ 正确
ougen_8 TouchIdle3   同上 3 个候选，idx 最大=TouchIdle25 ⇒ ✅ 正确
ougen_8 TouchIdle2   播 touch_idle2 后该点 hitAll=[TouchIdle10, TouchIdle2, TouchIdle25]
                      pill=「部位 TouchIdle25 → touch_idle25」
                      idx 最大=TouchIdle25(834) ⇒ ✅ 正确
baifeng TouchIdle15  该点 hitAll=[TouchIdle15(838), TouchIdle16(839)]
                      idx 最大=TouchIdle16(839) ⇒ 实播 touch_idle16 ✅ 正确
⇒ **4 条全是「我的判据错」，产品行为正确**
```

## 真源依据（docs §217 已取证，`GetDragPart` 反汇编）
```
lea ecx,[rax+1] / cmp r13d,ecx / cmovg ecx,r13d / cmovns r13d,ecx
⇒ 遍历 hitResults，对每个在 DragParts 里找下标，**取最大值**；idx=-1 跳过
⇒ 下标最大者胜（后注册的换装/互动区赢，标准三区输）
```

## ⇒ 判据校正
```
❌ 旧（错）：点该区中心 ⇒ 必须播**该区自己的** action
✅ 新（对）：点该区中心 ⇒ 必须播 **hitAll(该点) 里 idx 最大者** 对应的 action
   · 若 idx 最大者是该区自己 ⇒ 播它自己的（旧判据的特例）
   · 若被更高 idx 的区覆盖 ⇒ 播那个区的（旧判据会误判成"播错"）
```

## 本脚本
```
重跑 6 模型验证，A 类判据改为：
  ① 取该点击点的 hitAll（产品出口 __L2_HITALL，同源）
  ② 取各候选的 idx 与 action
  ③ 期望 = idx 最大者的 action
  ④ 实播必须 == 期望
⇒ 这样才是真源语义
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
MODELS = ['ougen_8', 'baifeng_2', 'aersasi_3', 'zhangwu_2',
          'gaoxiong_7', 'feiteliedadi_4']


def load_all():
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_l2d.json'), encoding='utf-8'))
    tpl = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), encoding='utf-8'))
    return raw, tpl


def truth_for(model, raw, tpl):
    sid = None
    for k, v in tpl.items():
        if isinstance(v, dict) and str(v.get('prefab') or '') == model:
            sid = str(k)
            break
    out = {}
    if sid is None:
        return out
    for k, v in raw.items():
        if not isinstance(v, dict) or str(v.get('ship_skin_id')) != sid:
            continue
        at = v.get('action_trigger')
        if not isinstance(at, dict) or at.get('type') != 2:
            continue
        draw = str(v.get('draw_able_name') or '').lower()
        if not draw:
            continue
        act = at.get('action')
        par = str(v.get('parameter') or '')
        if act:
            out[draw] = {'kind': 'A', 'action': str(act), 'param': None}
        elif at.get('circle') and par and par != 'empty':
            out[draw] = {'kind': 'B', 'action': None, 'param': par}
        else:
            out[draw] = {'kind': 'C', 'action': None, 'param': None}
    return out


GEO = """(()=>{try{
  const AREAS=%s;
  const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
  const core=im.coreModel, ppu=im.pixelsPerUnit;
  const cux=im.width/ppu, cuy=im.height/ppu;
  const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
  const out=[];
  for(const nm of AREAS){
    const a=(im.settings.hitAreas||[]).find(x=>String(x.Name)===nm);
    if(!a){ out.push({n:nm, err:'not-found'}); continue; }
    const idx=core.getDrawableIndex(a.Id);
    if(idx<0){ out.push({n:nm, err:'bad-idx'}); continue; }
    const p=core.getDrawableVertexPositions(idx);
    if(!p||!p.length){ out.push({n:nm, err:'no-pos'}); continue; }
    let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
    const pvx=sx/n, pvy=sy/n;
    const g=mdl.toGlobal(new PIXI.Point((pvx+cux/2)*ppu,(cuy/2-pvy)*ppu));
    const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
    let act=null;
    try{ const f=window.__l2ActionFor;
         if(typeof f==='function'){ const r=f(nm); if(r&&r.action) act=String(r.action); } }catch(e){}
    out.push({n:nm, idx:idx, inView:inView, act:act,
              cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y),
              pvx:+pvx.toFixed(3), pvy:+pvy.toFixed(3),
              gx:Math.round(g.x), gy:Math.round(g.y)});
  }
  return JSON.stringify(out);
}catch(e){return 'ERR:'+e.message;}})()"""

# 该点候选（含各自 idx 与 action）—— 产品出口同源
PICK = """(()=>{try{
  const PVX=%s, PVY=%s;
  const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
  const core=im.coreModel;
  let all=null, one=null;
  try{ if(typeof window.__L2_HITALL==='function') all=window.__L2_HITALL(PVX,PVY); }catch(e){}
  try{ if(typeof window.__L2_HIT==='function') one=window.__L2_HIT(PVX,PVY); }catch(e){}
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
  return JSON.stringify({hitAll:all, hitOne:one, cands:cands});
}catch(e){return 'ERR:'+e.message;}})()"""


def run_model(model, port, raw, tpl):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's681_%s_%d' % (model, os.getpid()))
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
        return None, 'FAIL CDP'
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
        return None, 'not-ready'
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    NAMES = """(()=>{try{
      const im=l2State.app.stage.children[0].internalModel;
      return JSON.stringify((im.settings.hitAreas||[]).map(a=>String(a.Name)));
    }catch(e){return 'ERR';}})()"""
    try:
        names = json.loads(ev(NAMES, 25))
    except Exception:
        CT.kill_tree(proc.pid, profile=prof)
        return None, 'no-names'

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var st=(m.internalModel.motionManager.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    def pval(pn):
        if not pn:
            return None
        return ev("(()=>{try{var c=window.__l2CoreRef();"
                  "var i=c.getParameterIndex(%s);"
                  "return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null;}"
                  "catch(e){return null;}})()" % _j.dumps(pn), 20)

    def geos():
        r = ev(GEO % _j.dumps(names), 45)
        try:
            return json.loads(r)
        except Exception:
            return []

    truth = truth_for(model, raw, tpl)
    g0 = geos()
    reach = {}
    for a in g0:
        if a.get('inView'):
            reach[a['n']] = a
    for a in [x for x in g0 if not x.get('inView') and x.get('act')][:26]:
        ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
           % _j.dumps(a['act']), 25)
        time.sleep(1.25)
        for b in geos():
            if b.get('n') == a['n'] and b.get('inView'):
                reach[a['n']] = b
                break

    rows = []
    for nm, pos in sorted(reach.items()):
        t = truth.get(str(nm).lower()) or {}
        kind = t.get('kind') or '-'
        exp_param = t.get('param')
        exp_act_self = t.get('action')

        # 回 idle → 需要时播 action 让其可点
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.8)
        cur = None
        for b in geos():
            if b.get('n') == nm and b.get('inView'):
                cur = b
                break
        if cur is None and exp_act_self:
            ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
               % _j.dumps(str(exp_act_self)), 25)
            time.sleep(1.25)
            for b in geos():
                if b.get('n') == nm and b.get('inView'):
                    cur = b
                    break
        if cur is None:
            rows.append({'model': model, 'name': nm, 'kind': kind,
                         'exp_action': exp_act_self, 'exp_param': exp_param,
                         'winner': None, 'winner_act': None,
                         'got_action': None, 'v_before': None,
                         'v_after': None, 'n_cand': 0,
                         'verdict': 'UNREACHABLE'})
            continue

        # **该点的候选**（真源语义：idx 最大者胜）
        pr = ev(PICK % (_j.dumps(cur['pvx']), _j.dumps(cur['pvy'])), 30)
        try:
            pd = json.loads(pr)
        except Exception:
            pd = {}
        cands = pd.get('cands') or []
        winner = max(cands, key=lambda x: x.get('idx', -1)) if cands else None
        wname = winner['n'] if winner else None
        wact = winner['act'] if winner else None

        pn = exp_param if kind == 'B' else None
        vb = pval(pn) if pn else None
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:121,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'ok';}catch(err){return 'ERR';}})()"
           % (cur['cx'], cur['cy']), 25)
        time.sleep(1.05)
        got = ev(GRP, 20)
        va = pval(pn) if pn else None

        if kind == 'A':
            if wact:
                verdict = 'A-ok' if str(wact).lower() == str(got).lower() else 'A-播错'
            else:
                verdict = 'A-无期望'
        elif kind == 'B':
            if vb is None or va is None:
                verdict = 'B-无法测'
            elif abs(va - vb) > 1e-6:
                verdict = 'B-ok'
            else:
                verdict = 'B-切错'
        else:
            verdict = 'C-无行为'

        rows.append({'model': model, 'name': nm, 'kind': kind,
                     'exp_action': wact, 'exp_param': pn,
                     'winner': wname, 'winner_act': wact,
                     'got_action': got, 'v_before': vb, 'v_after': va,
                     'n_cand': len(cands), 'verdict': verdict})

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(0.8)
    return {'rows': rows, 'total': len(names), 'reached': len(reach)}, None


def main():
    raw, tpl = load_all()
    allrows = []
    total = 0
    print('=' * 100)
    print('S681 多模型判定区验证（A 类判据 = 真源「下标最大者胜」）')
    print('=' * 100)
    for i, model in enumerate(MODELS):
        print('')
        print('### %s' % model)
        sys.stdout.flush()
        d, err = run_model(model, 13000 + i * 20, raw, tpl)
        if err:
            print('  ⚠️ %s' % err)
            continue
        total += d['total']
        allrows.extend(d['rows'])
        Ab = sum(1 for r in d['rows'] if r['verdict'] == 'A-播错')
        Bb = sum(1 for r in d['rows'] if r['verdict'] == 'B-切错')
        Un = sum(1 for r in d['rows'] if r['verdict'] == 'UNREACHABLE')
        nA = sum(1 for r in d['rows'] if r['kind'] == 'A')
        nB = sum(1 for r in d['rows'] if r['kind'] == 'B')
        print('  全部区 %d / 达到 %d (%d%%) / UNREACHABLE %d'
              % (d['total'], d['reached'],
                 int(100.0 * d['reached'] / max(1, d['total'])), Un))
        print('  A 类 %d（播错 %d） | B 类 %d（切错 %d）' % (nA, Ab, nB, Bb))

    print('')
    print('=' * 100)
    print('明细（A 类展示 idx 最大者；B 类展示参数变化）')
    print('=' * 100)
    print('  %-22s %-16s %-3s %-16s %-16s %-5s %s'
          % ('模型', '区名', '类', 'idx最大者act', '实播', '候选', '判定'))
    for r in allrows:
        if r['kind'] == 'B':
            exp = '%s:%s→%s' % (r['exp_param'], r['v_before'], r['v_after'])
            got = '—'
        else:
            exp = str(r['exp_action'])[:16]
            got = str(r['got_action'])[:16]
        print('  %-22s %-16s %-3s %-16s %-16s %-5s %s'
              % (r['model'], r['name'], r['kind'], str(exp)[:16], got,
                 r.get('n_cand'), r['verdict']))

    print('')
    print('=' * 100)
    nA = sum(1 for r in allrows if r['kind'] == 'A')
    nB = sum(1 for r in allrows if r['kind'] == 'B')
    Ab = sum(1 for r in allrows if r['verdict'] == 'A-播错')
    Bb = sum(1 for r in allrows if r['verdict'] == 'B-切错')
    Bu = sum(1 for r in allrows if r['verdict'] == 'B-无法测')
    Un = sum(1 for r in allrows if r['verdict'] == 'UNREACHABLE')
    Aok = sum(1 for r in allrows if r['verdict'] == 'A-ok')
    Bok = sum(1 for r in allrows if r['verdict'] == 'B-ok')
    tested = len(allrows) - Un
    print('判据1：A 类播错 **%d**（%d/%d ok）  B 类切错 **%d**（%d/%d ok，无法测 %d）'
          % (Ab, Aok, nA, Bb, Bok, nB, Bu))
    print('判据2：明细 %d 条（含通过项）' % len(allrows))
    print('判据3：可测 %d / 全部 %d = %d%%  （UNREACHABLE %d 单列）'
          % (tested, total, int(100.0 * tested / max(1, total)), Un))
    ok = (Ab == 0 and Bb == 0)
    print('')
    print('⇒ **%s**' % ('A/B 两条零缺陷判据成立 ✅' if ok else '有缺陷 ❌'))
    print('=' * 100)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())