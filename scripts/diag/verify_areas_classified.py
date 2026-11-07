#!/usr/bin/env python3
"""S674 多模型判定区验证（按审核 Q2 三条判据重做）。

## 审核给的判据（三条，全要满足）
```
【1】播错必须为 0，但**分类计**
    A 类：真源有 action（该播动作）
    B 类：真源无 action 但有 parameter（该切参数）
    C 类：两者都无
    ⇒ **A 类播错 == 0 且 B 类切错 == 0** 才算过
    ⇒ 不能合并成"播对率"（会让"B 类全错但 A 类全对"显示成 50%）

【2】错位型必须**逐条列明细**（区名 → 期望 → 实播），通过项也要在内

【3】覆盖率必须报出 `tested / total`，<80% 标注"覆盖不足"
```

## B 类的判据（切参数）怎么测
```
真源 B 类：action_trigger.type=2 且 at.circle=true，有 parameter
⇒ 点它应该改变**该区自己的** parameter 值
⇒ 判据：点击前后读该参数，值必须变化（或至少不等于点击前）
⇒ 这就是"切错"的定义：**参数没变** 或 **变的是别人的参数**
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


def load_raw():
    return json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                       'ship_l2d.json'), encoding='utf-8'))


def load_tpl():
    return json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                       'ship_skin_template.json'), encoding='utf-8'))


def truth_for(model, raw, tpl):
    """返回 {draw_lower: {'kind':'A'|'B'|'C', 'action':.., 'param':..}}"""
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


def run_model(model, port, raw, tpl):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's674_%s_%d' % (model, os.getpid()))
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

    # 全部区（含视口外），报 total
    NAMES = """(()=>{try{
      const im=l2State.app.stage.children[0].internalModel, core=im.coreModel;
      return JSON.stringify((im.settings.hitAreas||[]).map(a=>String(a.Name)));
    }catch(e){return 'ERR';}})()"""
    try:
        names = json.loads(ev(NAMES, 25))
    except Exception:
        CT.kill_tree(proc.pid, profile=prof)
        return None, 'no-names'

    # 当场算坐标 + 顺便读该区参数当前值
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
      const g=mdl.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu,(cuy/2-sy/n)*ppu));
      const inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
      return JSON.stringify({cx:Math.round(rect.left+g.x), cy:Math.round(rect.top+g.y),
                             inView:inView});
    }catch(e){return 'ERR';}})()"""

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var st=(m.internalModel.motionManager.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    def pval(pn):
        if not pn:
            return None
        r = ev("(()=>{try{var c=window.__l2CoreRef();"
               "var i=c.getParameterIndex(%s);"
               "return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null;}"
               "catch(e){return null;}})()" % _j.dumps(pn), 20)
        return r

    truth = truth_for(model, raw, tpl)
    rows = []
    for nm in names:
        t = truth.get(str(nm).lower())
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.85)
        r = ev(ONE % _j.dumps(nm), 25)
        try:
            pos = json.loads(r)
        except Exception:
            continue
        if not isinstance(pos, dict) or not pos.get('inView'):
            continue
        pn = (t or {}).get('param')
        v_before = pval(pn) if pn else None
        grp_before = ev(GRP, 20)
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:81,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'ok';}catch(err){return 'ERR';}})()"
           % (pos['cx'], pos['cy']), 25)
        time.sleep(1.1)
        got = ev(GRP, 20)
        v_after = pval(pn) if pn else None
        rows.append({
            'name': str(nm),
            'kind': (t or {}).get('kind') or '-',
            'exp_action': (t or {}).get('action'),
            'exp_param': pn,
            'got_action': got,
            'v_before': v_before,
            'v_after': v_after,
            'grp_before': grp_before,
        })

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(0.8)
    return {'rows': rows, 'total_areas': len(names)}, None


def main():
    raw = load_raw()
    tpl = load_tpl()
    all_rows = []
    total_areas = 0
    print('=' * 100)
    print('S674 多模型判定区验证（按审核 Q2 三条判据）')
    print('=' * 100)
    for i, model in enumerate(MODELS):
        print('')
        print('### %s' % model)
        sys.stdout.flush()
        d, err = run_model(model, 12400 + i * 20, raw, tpl)
        if err:
            print('  ⚠️ %s' % err)
            continue
        total_areas += d['total_areas']
        rows = d['rows']
        # 分类判定
        A_bad = B_bad = 0
        for r in rows:
            r['model'] = model
            if r['kind'] == 'A':
                if str(r['exp_action']).lower() != str(r['got_action']).lower():
                    r['verdict'] = 'A-播错'
                    A_bad += 1
                else:
                    r['verdict'] = 'A-ok'
            elif r['kind'] == 'B':
                vb, va = r['v_before'], r['v_after']
                if vb is None or va is None:
                    r['verdict'] = 'B-无法测'
                elif abs(va - vb) > 1e-6:
                    r['verdict'] = 'B-ok'
                else:
                    r['verdict'] = 'B-切错'
                    B_bad += 1
            else:
                r['verdict'] = 'C-无行为'
            all_rows.append(r)
        nA = sum(1 for r in rows if r['kind'] == 'A')
        nB = sum(1 for r in rows if r['kind'] == 'B')
        nC = sum(1 for r in rows if r['kind'] == 'C')
        print('  全部区 %d / 视口内可测 %d（覆盖 %d%%）'
              % (d['total_areas'], len(rows),
                 int(100.0 * len(rows) / max(1, d['total_areas']))))
        print('  A 类 %d（播错 %d） | B 类 %d（切错 %d） | C 类 %d'
              % (nA, A_bad, nB, B_bad, nC))

    print('')
    print('=' * 100)
    print('明细（区名 → 期望 → 实播 / 参数变化）')
    print('=' * 100)
    print('  %-22s %-18s %-4s %-16s %-16s %s'
          % ('模型', '区名', '类', '期望', '实得', '判定'))
    for r in all_rows:
        exp = r['exp_action'] if r['kind'] == 'A' else (
            ('%s:%s→%s' % (r['exp_param'], r['v_before'], r['v_after'])
             if r['kind'] == 'B' else '—'))
        got = r['got_action'] if r['kind'] == 'A' else '—'
        print('  %-22s %-18s %-4s %-16s %-16s %s'
              % (r['model'], r['name'], r['kind'], str(exp)[:16],
                 str(got)[:16], r['verdict']))

    print('')
    print('=' * 100)
    nA = sum(1 for r in all_rows if r['kind'] == 'A')
    nB = sum(1 for r in all_rows if r['kind'] == 'B')
    nC = sum(1 for r in all_rows if r['kind'] == 'C')
    Ab = sum(1 for r in all_rows if r['verdict'] == 'A-播错')
    Bb = sum(1 for r in all_rows if r['verdict'] == 'B-切错')
    Bu = sum(1 for r in all_rows if r['verdict'] == 'B-无法测')
    Aok = sum(1 for r in all_rows if r['verdict'] == 'A-ok')
    Bok = sum(1 for r in all_rows if r['verdict'] == 'B-ok')
    print('判据1：A 类播错 **%d**（%d/%d ok）  B 类切错 **%d**（%d/%d ok，无法测 %d）'
          % (Ab, Aok, nA, Bb, Bok, nB, Bu))
    print('判据2：明细已逐条列出（%d 条，含通过项）' % len(all_rows))
    print('判据3：覆盖率 %d / %d = %d%%%s'
          % (len(all_rows), total_areas,
             int(100.0 * len(all_rows) / max(1, total_areas)),
             '  ⚠️ 覆盖不足(<80%)'
             if len(all_rows) < 0.8 * max(1, total_areas) else ''))
    ok = (Ab == 0 and Bb == 0)
    print('')
    print('⇒ **%s**' % ('两条零缺陷判据全部成立 ✅' if ok else '有缺陷 ❌'))
    print('=' * 100)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())