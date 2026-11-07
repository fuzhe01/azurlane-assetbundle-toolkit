#!/usr/bin/env python3
"""S676 多模型判定区验证 + **推进式覆盖**（解决覆盖率 12% 问题）。

## 依据
```
S675 实测：视口外 8 个有 action 的区，播对应动作后 **8/8 全部进视口**
⇒ 推进式覆盖方法可行
⇒ 覆盖率可从 12% 提到接近 100%
```

## 审核的 Q2 三条判据（全部保留）
```
【1】A 类播错 == 0 且 B 类切错 == 0（分类计，不合并）
【2】明细逐条列出（含通过项）
【3】覆盖率 tested/total 必须报出
```

## 覆盖策略（三层，逐层升级）
```
① 静止态在视口内 ⇒ 直接测
② 静止态不在视口但有 action ⇒ **播该 action**，再算坐标，在视口则测
③ 仍不在 ⇒ 标 UNREACHABLE（客观事实，单列，不算通过也不算失败）
⇒ 覆盖率分母改为「可测区 = ①+②」，UNREACHABLE 单列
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
    const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
    const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
    let act=null;
    try{ const f=window.__l2ActionFor;
         if(typeof f==='function'){ const r=f(nm); if(r&&r.action) act=String(r.action); } }catch(e){}
    out.push({n:nm, idx:idx, inView:inView, act:act,
              cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y),
              gx:Math.round(g.x), gy:Math.round(g.y)});
  }
  return JSON.stringify(out);
}catch(e){return 'ERR:'+e.message;}})()"""


def run_model(model, port, raw, tpl):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's676_%s_%d' % (model, os.getpid()))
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
        r = ev(GEO % _j.dumps(names), 40)
        try:
            return json.loads(r)
        except Exception:
            return []

    truth = truth_for(model, raw, tpl)

    # ① 静止态几何
    g0 = geos()
    reach = {}          # name -> gx/gy/cx/cy
    for a in g0:
        if a.get('inView'):
            reach[a['n']] = a

    # ② 推进式：视口外且有 action ⇒ 播该 action 再算
    adv = [a for a in g0 if not a.get('inView') and a.get('act')]
    for a in adv[:26]:
        nm, act = a['n'], a['act']
        ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
           % _j.dumps(act), 25)
        time.sleep(1.25)
        rr = geos()
        for b in rr:
            if b.get('n') == nm and b.get('inView'):
                reach[nm] = b
                break

    # ③ 回 idle 后逐个测
    rows = []
    for nm, pos in sorted(reach.items()):
        t = truth.get(str(nm).lower()) or {}
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.8)
        # 重新算该区坐标（避免过期）
        rr = geos()
        cur = None
        for b in rr:
            if b.get('n') == nm and b.get('inView'):
                cur = b
                break
        if cur is None:
            # 回 idle 后不在视口 ⇒ 需要重新播它的 action 才能点
            act = t.get('action')
            if act:
                ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()"
                   % _j.dumps(str(act)), 25)
                time.sleep(1.2)
                rr = geos()
                for b in rr:
                    if b.get('n') == nm and b.get('inView'):
                        cur = b
                        break
            if cur is None:
                rows.append({'model': model, 'name': nm,
                             'kind': t.get('kind') or '-',
                             'exp_action': t.get('action'),
                             'exp_param': t.get('param'),
                             'got_action': None, 'v_before': None,
                             'v_after': None, 'verdict': 'UNREACHABLE'})
                continue
        pn = t.get('param')
        vb = pval(pn) if pn else None
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:91,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'ok';}catch(err){return 'ERR';}})()"
           % (cur['cx'], cur['cy']), 25)
        time.sleep(1.05)
        got = ev(GRP, 20)
        va = pval(pn) if pn else None
        kind = t.get('kind') or '-'
        if kind == 'A':
            verdict = ('A-ok' if str(t.get('action')).lower()
                       == str(got).lower() else 'A-播错')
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
                     'exp_action': t.get('action'), 'exp_param': pn,
                     'got_action': got, 'v_before': vb, 'v_after': va,
                     'verdict': verdict})

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(0.8)
    return {'rows': rows, 'total': len(names), 'reached': len(reach)}, None


def main():
    raw, tpl = load_all()
    allrows = []
    total = 0
    print('=' * 100)
    print('S676 多模型判定区验证 + 推进式覆盖')
    print('=' * 100)
    for i, model in enumerate(MODELS):
        print('')
        print('### %s' % model)
        sys.stdout.flush()
        d, err = run_model(model, 12600 + i * 20, raw, tpl)
        if err:
            print('  ⚠️ %s' % err)
            continue
        total += d['total']
        rows = d['rows']
        allrows.extend(rows)
        Ab = sum(1 for r in rows if r['verdict'] == 'A-播错')
        Bb = sum(1 for r in rows if r['verdict'] == 'B-切错')
        Un = sum(1 for r in rows if r['verdict'] == 'UNREACHABLE')
        nA = sum(1 for r in rows if r['kind'] == 'A')
        nB = sum(1 for r in rows if r['kind'] == 'B')
        print('  全部区 %d / 达到(可点) %d (%d%%) / UNREACHABLE %d'
              % (d['total'], d['reached'],
                 int(100.0 * d['reached'] / max(1, d['total'])), Un))
        print('  A 类 %d（播错 %d） | B 类 %d（切错 %d）' % (nA, Ab, nB, Bb))

    print('')
    print('=' * 100)
    print('明细')
    print('=' * 100)
    print('  %-22s %-18s %-3s %-18s %-16s %s'
          % ('模型', '区名', '类', '期望', '实得', '判定'))
    for r in allrows:
        if r['kind'] == 'A':
            exp = r['exp_action']
            got = r['got_action']
        elif r['kind'] == 'B':
            exp = '%s:%s→%s' % (r['exp_param'], r['v_before'], r['v_after'])
            got = '—'
        else:
            exp = '—'
            got = '—'
        print('  %-22s %-18s %-3s %-18s %-16s %s'
              % (r['model'], r['name'], r['kind'], str(exp)[:18],
                 str(got)[:16], r['verdict']))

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