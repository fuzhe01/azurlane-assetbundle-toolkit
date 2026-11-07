#!/usr/bin/env python3
"""A1 交叉验证：`vis` / `opacity` / 退化框 / 画布求交 —— 四个判据是什么关系？

## 上一步数据暴露的巧合（必须解释，否则会误判）
```
静止态 vis=true 10 个 → 尺寸 3.9x3.9（真实）
静止态 vis=false 34 个 → 尺寸 0.5x0.5 或 0.7x0.7（★ 退化）
```
0.5×0.5 正是 `gallery_src/index.html` 里记过的「Cubism 隐藏件退化尺寸」。

⇒ **`vis=false` 与「退化框」极可能是同一件事**，不是两个独立判据。

## 要证的四件事
| # | 问题 | 判据 |
|---|---|---|
| V1 | `vis=true` 集合 == `inCanvas=true` 集合？ | 集合相等 |
| V2 | `vis=false` 集合 == 退化框集合（面积 < 1 或 w/h < 1）？ | 集合相等 |
| V3 | `vis` 与 `opacity` 是否完全同步？ | 逐条相等 |
| V4 | 播动作时 `vis` 变化的那些区，几何是否同时变化？ | 变化集合相等 |

## 为什么必须做
若 V1+V2 成立 ⇒ **`vis` 判据 ≈ 退化框判据 ≈ 画布求交判据**，
三者是一件事的三种表达 ⇒ §C4 的「44→10」不是事故而是**正确结果**，
只是当时我把它当成「过滤过头」而回滚了。

反之若不等 ⇒ 说明 `vis` 是独立信息，值得单独实现。

用法:
  py -3 scripts/diag/a1_cross_verify.py --model ougen_8
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PREF = os.path.join(ROOT, '.diag', 'a1xv')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

SNAP_JS = r"""(()=>{
  const L = (typeof l2State!=='undefined') ? l2State : null;
  const mdl = (L && L.app && L.app.stage && L.app.stage.children[0]) || null;
  const im = mdl ? mdl.internalModel : null;
  if(!im || !im.coreModel) return JSON.stringify({ready:false});
  const core = im.coreModel;
  const ppu = im.pixelsPerUnit || 1;
  const cux = im.width/ppu, cuy = im.height/ppu;
  const XMIN=-cux/2, XMAX=cux/2, YMIN=-cuy/2, YMAX=cuy/2;
  const ids = core._model ? core._model.drawables.ids : [];
  const out = [];
  for(let i=0;i<ids.length;i++){
    const id = String(ids[i]);
    if(!/^Touch/i.test(id)) continue;
    let vis=null, op=null, das=null, degree=null;
    try{ vis = !!core.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ op = core.getDrawableOpacity(i); }catch(e){}
    try{ das = !!core.getDrawableDynamicFlagIsDoubleSided ? core.getDrawableDynamicFlagIsDoubleSided(i) : null; }catch(e){}
    try{ degree = core.getDrawableVertexPositionCount ? core.getDrawableVertexPositionCount(i) : null; }catch(e){}
    let x0=null,y0=null,x1=null,y1=null,w=null,h=null,area=null,inCanvas=null;
    try{
      const p = core.getDrawableVertexPositions(i);
      if(p && p.length){
        x0=1e9;y0=1e9;x1=-1e9;y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        w=x1-x0; h=y1-y0; area=w*h;
        inCanvas=(x1>=XMIN&&x0<=XMAX&&y1>=YMIN&&y0<=YMAX);
      }
    }catch(e){}
    out.push({id, vis, op, w, h, area, inCanvas, x0,y0,x1,y1, nVert: degree});
  }
  const groups = Object.keys((im.motionManager||{}).motionGroups||{});
  return JSON.stringify({ready:true, groups, rows:out, cux, cuy});
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('a1_cross_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9855)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pref_esc = PREF.replace('\\', '\\\\')
    ps_kill = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref_esc}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'{BASE_URL}?ship={a.model}&_t={int(time.time()*1000)}'
    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
                        '--disable-background-timer-throttling',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1600,1000', url],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, timeout=60):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + timeout
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:200]}
                return r.get('result', {}).get('value')
        return None

    ok = False
    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()", 30) is True:
            ok = True
            break
    if not ok:
        print('✗ 模型未就绪')
        return 2

    time.sleep(3)

    print('=' * 96)
    print(f'A1 交叉验证：四个判据是什么关系（{a.model}）')
    print('=' * 96)

    v = ev(SNAP_JS, 40)
    try:
        S = json.loads(v) if isinstance(v, str) else v
    except Exception:
        print(f'✗ 读取失败: {str(v)[:150]}')
        return 2
    if not S.get('ready'):
        print('✗ 快照未就绪')
        return 2

    rows = S['rows']
    n = len(rows)
    print(f'\nTouch* {n} 个')

    def s_of(pred):
        return {r['id'] for r in rows if pred(r)}

    vis_true = s_of(lambda r: r['vis'] is True)
    vis_false = s_of(lambda r: r['vis'] is False)
    inc_true = s_of(lambda r: r['inCanvas'] is True)
    inc_false = s_of(lambda r: r['inCanvas'] is False)
    op_pos = s_of(lambda r: (r['op'] or 0) > 0.001)
    degenerate = s_of(lambda r: (r['area'] is not None and r['area'] < 1.0)
                      or (r['w'] is not None and min(r['w'], r['h'] or 1) < 1.0))

    print(f'\n【集合大小】')
    print(f'  vis=true        {len(vis_true)}')
    print(f'  vis=false       {len(vis_false)}')
    print(f'  inCanvas=true   {len(inc_true)}')
    print(f'  退化框           {len(degenerate)}')
    print(f'  opacity>0       {len(op_pos)}')

    # ---------- V1 ----------
    print(f'\n【V1】vis=true == inCanvas=true ?')
    print(f'  只在 vis_true: {sorted(vis_true - inc_true)}')
    print(f'  只在 inc_true: {sorted(inc_true - vis_true)}')
    print(f'  ⇒ {"✅ 集合相等" if vis_true == inc_true else "❌ 不等"}')

    # ---------- V2 ----------
    print(f'\n【V2】vis=false == 退化框 ?')
    print(f'  只在 vis_false: {sorted(vis_false - degenerate)[:8]}')
    print(f'  只在 退化框:    {sorted(degenerate - vis_false)[:8]}')
    print(f'  ⇒ {"✅ 集合相等" if vis_false == degenerate else "❌ 不等"}')

    # ---------- V3 ----------
    print(f'\n【V3】vis 与 opacity 是否同步 ?')
    mismatch = [(r['id'], r['vis'], r['op']) for r in rows
                if (r['vis'] is True) != ((r['op'] or 0) > 0.001)]
    print(f'  不一致 {len(mismatch)} 个')
    for m in mismatch[:8]:
        print(f'    {m[0]}: vis={m[1]} op={m[2]}')
    print(f'  ⇒ {"✅ 完全同步" if not mismatch else "⚠️ 有差异"}')

    # ---------- 明细表 ----------
    print(f'\n【明细】vis=true 的全部（这些是「当前可点」）')
    print(f'  {"id":<18}{"op":>7}{"w×h":>14}{"inCanvas":>10}')
    for r in sorted(rows, key=lambda x: str(x['id'])):
        if r['vis'] is True:
            print(f'  {r["id"]:<18}{r["op"] or 0:>7.3f}'
                  f'{f"{r[chr(119)]:.2f}x{r[chr(104)]:.2f}":>14}'
                  f'{str(r["inCanvas"]):>10}')

    print(f'\n【明细】vis=false 的尺寸分布')
    sizes = {}
    for r in rows:
        if r['vis'] is False:
            key = f'{r["w"]:.2f}x{r["h"]:.2f}' if r['w'] is not None else 'n/a'
            sizes[key] = sizes.get(key, 0) + 1
    for k, c in sorted(sizes.items(), key=lambda x: -x[1]):
        print(f'    {k}: {c} 个')

    # ---------- 结论 ----------
    print('\n' + '=' * 96)
    print('【结论】')
    print('=' * 96)
    same1 = vis_true == inc_true
    same2 = vis_false == degenerate
    same3 = not mismatch
    if same1 and same2 and same3:
        print('  ⇒ **V1+V2+V3 全部成立**')
        print('  ⇒ `vis` 判据 ≡ 退化框判据 ≡ 画布求交判据 —— **三者是同一件事的三种表达**')
        print('  ⇒ §C4 的「44→10」不是事故，而是**正确结果**；')
        print('     当时我判定「过滤过头」并回滚，是基于错误的解读。')
        print('  ⇒ 但**仍不能直接用静止态快照**：播放时 vis 会变（已实测），必须实时读。')
    else:
        print(f'  ⇒ V1 {"✅" if same1 else "❌"} / V2 {"✅" if same2 else "❌"} / V3 {"✅" if same3 else "❌"}')
        print('  ⇒ 各判据是**独立信息**，需分别对待')

    with open(os.path.join(ROOT, '.diag', f'a1_xv_{a.model}.json'), 'w', encoding='utf-8') as f:
        json.dump({'model': a.model, 'rows': rows,
                   'sets': {'vis_true': sorted(vis_true), 'vis_false': sorted(vis_false),
                            'inc_true': sorted(inc_true), 'degenerate': sorted(degenerate),
                            'op_pos': sorted(op_pos)}}, f, ensure_ascii=False, indent=1)

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
