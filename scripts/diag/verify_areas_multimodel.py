#!/usr/bin/env python3
"""S672 多模型验证判定区点击修复（不只 ougen_8）。

## 为什么必须多模型
```
ougen_8 的错位型（TouchIdle7 → touch_idle8）只是本皮肤情况
别的皮肤错位方式不同 ⇒ **单模型通过 ≠ 全局通过**
⇒ 判据：扫 N 个模型 × 每模型全部视口内判定区，真实 pointer 点击 vs 真源 action
   要求「播错 0」（任何播错都是真缺陷）
```

## 样本选择（按 type=2 带 action 行数降序，覆盖不同规模）
```
feiteliedadi_4  60 行   ← 最大
gaoxiong_7      59 行
zhangwu_2       51 行
aersasi_3       48 行
ougen_8         28 行   ← 已验过的对照
baifeng_2       26 行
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


def want_for(model):
    """真源：该模型 type=2 且带 action 的 (draw → action)"""
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_l2d.json'), encoding='utf-8'))
    tpl = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), encoding='utf-8'))
    sid = None
    for k, v in tpl.items():
        if isinstance(v, dict) and str(v.get('prefab') or '') == model:
            sid = str(k)
            break
    if sid is None:
        return {}
    out = {}
    for k, v in raw.items():
        if not isinstance(v, dict) or str(v.get('ship_skin_id')) != sid:
            continue
        at = v.get('action_trigger')
        if not (isinstance(at, dict) and at.get('type') == 2):
            continue
        act = at.get('action')
        draw = str(v.get('draw_able_name') or '')
        if act and draw:
            out[draw.lower()] = str(act)
    return out


def run_model(model, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    prof = os.path.join(ROOT, '.diag', 's672_%s_%d' % (model, os.getpid()))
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
      const im=l2State.app.stage.children[0].internalModel, core=im.coreModel;
      return JSON.stringify((im.settings.hitAreas||[]).map(a=>String(a.Name)));
    }catch(e){return 'ERR';}})()"""
    try:
        names = json.loads(ev(NAMES, 25))
    except Exception:
        CT.kill_tree(proc.pid, profile=prof)
        return None, 'no-names'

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

    want = want_for(model)
    res = []
    for nm in names:
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.85)
        r = ev(ONE % _j.dumps(nm), 25)
        try:
            pos = json.loads(r)
        except Exception:
            continue
        if not isinstance(pos, dict) or not pos.get('inView'):
            continue
        ev("(()=>{try{var wrap=document.getElementById('l2wrap');"
           "var e={bubbles:true,cancelable:true,pointerId:71,"
           "clientX:%d,clientY:%d,button:0};"
           "wrap.dispatchEvent(new PointerEvent('pointerdown',e));"
           "window.dispatchEvent(new PointerEvent('pointerup',e));"
           "return 'ok';}catch(err){return 'ERR';}})()"
           % (pos['cx'], pos['cy']), 25)
        time.sleep(1.1)
        got = ev(GRP, 20)
        exp = want.get(str(nm).lower())
        res.append({'name': nm, 'exp': exp, 'got': got})

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(0.8)
    return res, None


def main():
    total_ok = 0
    total_bad = 0
    total_na = 0
    allbad = []
    print('=' * 96)
    print('S672 多模型判定区点击验证（真实 pointer，每区当场算坐标）')
    print('=' * 96)
    for i, model in enumerate(MODELS):
        print('')
        print('### %s' % model)
        sys.stdout.flush()
        res, err = run_model(model, 12340 + i * 20)
        if err:
            print('  ⚠️ %s' % err)
            continue
        ok = bad = na = 0
        for r in res:
            exp, got, nm = r['exp'], r['got'], r['name']
            if exp is None:
                na += 1
            elif str(exp).lower() == str(got).lower():
                ok += 1
            else:
                bad += 1
                allbad.append((model, nm, exp, got))
        print('  视口内 %d 个：播对 %d / 播错 **%d** / 无 action %d'
              % (len(res), ok, bad, na))
        total_ok += ok
        total_bad += bad
        total_na += na
    print('')
    print('=' * 96)
    print('合计：播对 %d / 播错 **%d** / 无 action %d' % (total_ok, total_bad, total_na))
    den = total_ok + total_bad
    if den:
        print('播对率 %.1f%%（分母 = 播对+播错）' % (100.0 * total_ok / den))
    if allbad:
        print('')
        print('=== 播错明细 ===')
        for model, nm, exp, got in allbad:
            print('  %-22s %-18s 真源=%-16r 实际=%r' % (model, nm, exp, got))
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())