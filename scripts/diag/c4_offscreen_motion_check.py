#!/usr/bin/env python3
"""关键验证：那 33 个「静止态在画布外」的判定区，播对应动作时会不会进画面？

## 用户的质疑（必须回答）
> 「44 到 11 是 C4 的判断吗？判断区怎么会这么少？」

区分两个量：
- **登记判定区 44 个**（一个没少）
- **静止态在画布内 11 个**

用户的原始诉求是：「**被动作移出画面后不该可点**」（他举的例子 TouchDrag15/16 恰在 11 个之内）。
我做成了「在画布外就不可点」。对「静止态就在画布外」的那 33 个，两者结论不同。

## 判据（决定性）
对每个「静止态在画布外」的区，找到它对应的动作组，播该动作后测：
1. 该区顶点是否进入画布
2. 若进入 ⇒ 静止不可点、播时可变回可点 ⇒ **我的判据正确**
3. 若从不进入 ⇒ 该区**永远不可点** ⇒ **44→11 是真少了**，判据错了

## 为什么这个验证必须做
若结果是 3，说明这些区是**真实可交互但顶点不在画布**的——那画布求交就误杀了一批真功能。
这正是 2026-11-04 那次「44→10」事故的同类风险，必须用数据判死。

用法:
  py -3 scripts/diag/c4_offscreen_motion_check.py --model ougen_8
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PREF = os.path.join(ROOT, '.diag', 'c4mchk')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

# 第一步：读全部 Touch* 的静止态几何 + 列出动作组
STATIC_JS = r"""(()=>{
  const L = (typeof l2State!=='undefined') ? l2State : null;
  const im = (L&&L.app&&L.app.stage&&L.app.stage.children[0])
             ? L.app.stage.children[0].internalModel : null;
  if(!im) return JSON.stringify({ready:false});
  const core = im.coreModel;
  const ppu = im.pixelsPerUnit || 1;
  const cux = im.width/ppu, cuy = im.height/ppu;
  const XMIN=-cux/2, XMAX=cux/2, YMIN=-cuy/2, YMAX=cuy/2;
  const ids = core._model ? core._model.drawables.ids : [];
  const rows = [];
  for(let i=0;i<ids.length;i++){
    const id = String(ids[i]);
    if(!/^Touch/i.test(id)) continue;
    const p = core.getDrawableVertexPositions(i);
    if(!p || !p.length) { rows.push({id, noVert:true}); continue; }
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k+1<p.length;k+=2){
      if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
      if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
    }
    const ins = (x1>=XMIN && x0<=XMAX && y1>=YMIN && y0<=YMAX);
    rows.push({id, i, x0,y0,x1,y1, inCanvas:ins});
  }
  const mm = im.motionManager || {};
  const groups = Object.keys(mm.motionGroups || {});
  return JSON.stringify({ready:true, XMIN,XMAX,YMIN,YMAX, cux,cuy, rows, groups});
})()"""

# 第二步：播指定动作组，推进到指定进度，读指定 drawable 的几何
def play_and_measure_js(group, draw_ids, pct):
    ids_js = json.dumps(draw_ids)
    return r"""(()=>{
  const L = (typeof l2State!=='undefined') ? l2State : null;
  const im = (L&&L.app&&L.app.stage&&L.app.stage.children[0])
             ? L.app.stage.children[0].internalModel : null;
  if(!im) return JSON.stringify({ok:false, why:'no im'});
  const core = im.coreModel;
  const mm = im.motionManager;
  const ppu = im.pixelsPerUnit || 1;
  const cux = im.width/ppu, cuy = im.height/ppu;
  const XMIN=-cux/2, XMAX=cux/2, YMIN=-cuy/2, YMAX=cuy/2;

  // 推帧真源：_stateTimeSeconds - _startTimeSeconds
  let pushed = 0;
  try{
    const groups = mm.motionGroups || {};
    const arr = groups['GRP'] || [];
    for(const e of arr){
      if(e && typeof e.isFinished==='function' && !e.isFinished()
         && e._startTimeSeconds>=0 && e.duration>0){
        e._stateTimeSeconds = e._startTimeSeconds + e.duration * PCT;
        pushed = 1;
        break;
      }
    }
  }catch(e){}
  core.update();

  const want = WANT;
  const out = [];
  for(const did of want){
    let ix = -1;
    try { ix = core.getDrawableIndex(did); } catch(e){}
    if(ix<0){ out.push({id:did, missing:true}); continue; }
    const p = core.getDrawableVertexPositions(ix);
    if(!p || !p.length){ out.push({id:did, noVert:true}); continue; }
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k+1<p.length;k+=2){
      if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
      if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
    }
    const ins = (x1>=XMIN && x0<=XMAX && y1>=YMIN && y0<=YMAX);
    out.push({id:did, x0,y0,x1,y1, inCanvas:ins});
  }
  return JSON.stringify({ok:true, pushed, group:'GRP', pct:PCT, out});
})()""".replace('GRP', group).replace('WANT', ids_js).replace('PCT', str(pct))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9760)
    ap.add_argument('--max-groups', type=int, default=0, help='最多测几个动作组（0=全部）')
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    prof = os.path.join(PREF, a.model)
    os.makedirs(prof, exist_ok=True)
    pref_esc = PREF.replace('\\', '\\\\')
    ps_kill = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref_esc}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'{BASE_URL}?ship={a.model}&_t={int(time.time()*1000)}'
    chrome_tree.launch([
        P.CHROME, f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
        f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
        '--headless=new', '--window-size=1400,950', url,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws_url = None
    t0 = time.time()
    while time.time() - t0 < 45:
        try:
            for t in json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json', timeout=2)):
                if 'gallery_v2' in (t.get('url') or '') and t.get('webSocketDebuggerUrl'):
                    ws_url = t['webSocketDebuggerUrl']
                    break
        except Exception:
            pass
        if ws_url:
            break
        time.sleep(0.4)
    if not ws_url:
        print('✗ 拿不到 target')
        return 2

    ws = websocket.create_connection(ws_url, timeout=90)
    mid = [0]

    def ev(expr, timeout_s=30):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + timeout_s
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:150]}
                return r.get('result', {}).get('value')
        return None

    # 等就绪
    for _ in range(50):
        time.sleep(0.7)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()") is True:
            break
    else:
        print('✗ 模型未就绪')
        return 2
    time.sleep(1.5)

    st = ev(STATIC_JS)
    try:
        S = json.loads(st) if isinstance(st, str) else st
    except Exception:
        print(f'✗ 读静态失败: {st}')
        return 2
    if not S.get('ready'):
        print('✗ 静态读取未就绪')
        return 2

    print('=' * 92)
    print(f'验证：画布外判定区播动作后是否进画面（{a.model}）')
    print('=' * 92)
    print(f'画布 x∈[{S["XMIN"]:.2f},{S["XMAX"]:.2f}] y∈[{S["YMIN"]:.2f},{S["YMAX"]:.2f}]')
    rows = S['rows']
    inside = [r for r in rows if r.get('inCanvas')]
    outside = [r for r in rows if not r.get('inCanvas') and not r.get('noVert')]
    print(f'Touch* 共 {len(rows)}：静止在画布内 {len(inside)} / 画布外 {len(outside)}')
    print(f'动作组 {len(S["groups"])} 个')

    # 给每个画布外的区猜动作组名
    def guess_group(did):
        n = did.lower()
        # TouchDrag1 -> touch_drag1 ; TouchIdle3 -> touch_idle3
        m = n.replace('touch', 'touch_')
        cands = [m, n]
        # 也试直接同名与去编号
        return [c for c in cands if c in S['groups']]

    # 冻结 ticker，避免呼吸噪声
    ev("(()=>{try{const L=(typeof l2State!=='undefined')?l2State:null;"
       "L.app.ticker.stop();}catch(e){} return 1;})()")
    time.sleep(0.4)

    results = []
    groups_tested = 0
    for r in outside:
        gs = guess_group(r['id'])
        if not gs:
            results.append({'id': r['id'], 'group': None, 'entered': None,
                            'note': '无同名动作组'})
            continue
        g = gs[0]
        if a.max_groups and groups_tested >= a.max_groups:
            break
        groups_tested += 1
        # 播该组
        ev(f"(()=>{{try{{const L=(typeof l2State!=='undefined')?l2State:null;"
           f"L.app.stage.children[0].internalModel.motionManager.startMotion('{g}',0,3);"
           f"}}catch(e){{}} return 1;}})()")
        time.sleep(0.8)
        # 在多个进度采样，看是否曾进入画布
        entered = False
        best = None
        for pct in (0.2, 0.5, 0.8, 1.0):
            js = play_and_measure_js(g, [r['id']], pct)
            v = ev(js, 20)
            try:
                d = json.loads(v) if isinstance(v, str) else v
            except Exception:
                continue
            if not isinstance(d, dict) or not d.get('ok'):
                continue
            for o in d.get('out') or []:
                if o.get('inCanvas'):
                    entered = True
                    best = (pct, o)
                    break
            if entered:
                break
        results.append({'id': r['id'], 'group': g, 'entered': entered,
                        'best': best, 'static': {'x0': r['x0'], 'x1': r['x1'],
                                                 'y0': r['y0'], 'y1': r['y1']}})
        print(f'  {r["id"]:<18} 组={g:<18} 播后进画面: '
              f'{"✅ 是" if entered else "❌ 否"}'
              + (f'  (pct={best[0]}, x[{best[1]["x0"]:.1f},{best[1]["x1"]:.1f}])' if best else ''))

    # 恢复
    ev("(()=>{try{const L=(typeof l2State!=='undefined')?l2State:null;"
       "L.app.ticker.start();}catch(e){} return 1;})()")
    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ---------- 汇总 ----------
    tot = len(results)
    has_grp = [r for r in results if r['group']]
    entered = [r for r in has_grp if r['entered']]
    never = [r for r in has_grp if not r['entered']]
    nogrp = [r for r in results if not r['group']]

    print('\n' + '=' * 92)
    print('汇总')
    print(f'  画布外区 {tot} 个')
    print(f'    有同名动作组 {len(has_grp)}')
    print(f'      播后**进入**画布 {len(entered)}  ← 静止不可点、播时可变回可点（判据正确）')
    print(f'      播后**从不**进入 {len(never)}  ← 永远不可点（需检查是否误杀）')
    print(f'    无同名动作组 {len(nogrp)}  ← 可能本就是纯参数区/未启用')

    if never:
        print(f'\n  ⚠️ 「从不进入」的 {len(never)} 个（这些若真可交互，说明画布求交误杀了）:')
        for r in never[:15]:
            st = r['static']
            print(f'    {r["id"]:<18} 组={r["group"]:<18} '
                  f'静止 x[{st["x0"]:.0f},{st["x1"]:.0f}] y[{st["y0"]:.0f},{st["y1"]:.0f}]')

    print('\n【结论】')
    if never:
        print(f'  ⚠️ 有 {len(never)} 个区播对应动作后仍在画布外 ⇒ 它们**永远不可点**')
        print('     ⇒ 需判断这些区是否本来就该可交互（若应该，则画布求交误杀）')
    else:
        print('  ✅ 所有有动作组的画布外区，播动作后都能进入画面')
        print('     ⇒ 「静止态在画布外 ⇒ 不可点」是正确的：它们播时才可点')

    with open(os.path.join(ROOT, '.diag', f'c4_offscreen_motion_{a.model}.json'),
              'w', encoding='utf-8') as f:
        json.dump({'model': a.model, 'static': S, 'results': results}, f,
                  ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
