#!/usr/bin/env python3
"""A 阶段：测 `Touch*` 标记件的 `getDrawableDynamicFlagIsVisible` 真值。

## 为什么必须测这一条
§220 已经把链路读通：`Flags bit0 (IsVisible)` → `MeshRenderer.enabled` → `Raycast` 的
`if(!enabled) continue`。**web 侧的等价物是 `drawable.visible`。**

但有个致命前提没验：**`Touch*` 标记件在游戏里的 `IsVisible` 到底是什么？**

| 若真值 | 后果 |
|---|---|
| 恒 `true` | 用 `visible` 做可点判据 ⇒ 所有区可点 ⇒ **判据无效**（等于没加）|
| 恒 `false` | 用 `visible` 做可点判据 ⇒ **所有区都不可点**（全灭）|
| **随动作变化** | 判据有效 ⇒ 可以做，且能解决用户的原始问题 |

⇒ **这一条决定 A 的结论，也决定 B 能不能做。**

## 测量设计（必须分三种时机）
对每个 `Touch*` drawable 在三个时刻读 vis：
1. **静止态**（idle 播完、抖动停止）
2. **播 `touch_idleN` 动作中**（该区对应动作播放时）
3. **播无关动作中**（如 `login`）

并同时记录 opacity（对照：opacity 是否也是判据的候选）。

## 判据（能证伪）
- 若三态全是 `true` ⇒ 标记件恒可见 ⇒ **`visible` 不能做判据**
- 若静止 `false`、动作中 `true` ⇒ **完美判据**（正是用户要的「移出后不可点」）
- 若全程 `false` ⇒ 标记件是纯逻辑件，`visible` 无关

用法:
  py -3 scripts/diag/a1_touch_visible_truth.py --model ougen_8
  py -3 scripts/diag/a1_touch_visible_truth.py --model qiershazhi_2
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
PREF = os.path.join(ROOT, '.diag', 'a1vis')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

# 一次 RPC 内：读全部 Touch* 的 vis/opacity/几何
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
    let vis=null, op=null;
    try{ vis = !!core.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ op = core.getDrawableOpacity ? +core.getDrawableOpacity(i) : null; }catch(e){}
    let inCanvas=null, w=null, h=null;
    try{
      const p = core.getDrawableVertexPositions(i);
      if(p && p.length){
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        w=x1-x0; h=y1-y0;
        inCanvas=(x1>=XMIN&&x0<=XMAX&&y1>=YMIN&&y0<=YMAX);
      }
    }catch(e){}
    out.push({id, vis, op, inCanvas, w, h});
  }
  const groups = Object.keys((im.motionManager||{}).motionGroups||{});
  return JSON.stringify({ready:true, groups, rows:out, cux, cuy});
})()"""


def collect(ws, mid, ev, label):
    v = ev(SNAP_JS, 30)
    try:
        d = json.loads(v) if isinstance(v, str) else v
    except Exception:
        d = {'ready': False}
    return d


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('a1_touch_visible_truth'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9850)
    ap.add_argument('--wait', type=float, default=3.0)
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
        print('✗ 连不上页面')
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

    # 等模型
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

    print('=' * 96)
    print(f'A1：`Touch*` 的 getDrawableDynamicFlagIsVisible 真值（{a.model}）')
    print('=' * 96)

    time.sleep(a.wait)

    # ---------- ① 静止态 ----------
    s0 = collect(ws, mid, ev, 'static')
    if not s0.get('ready'):
        print('✗ 读静止态失败')
        return 2
    rows = s0['rows']
    groups = s0['groups']
    print(f'\nTouch* 共 {len(rows)} 个，动作组 {len(groups)} 个')
    print(f'画布 {s0["cux"]:.2f} x {s0["cuy"]:.2f}')

    def summarize(rows, tag):
        vis_t = [r for r in rows if r['vis'] is True]
        vis_f = [r for r in rows if r['vis'] is False]
        vis_n = [r for r in rows if r['vis'] is None]
        op_pos = [r for r in rows if r['op'] is not None and r['op'] > 0.001]
        print(f'  [{tag}] vis=true {len(vis_t)} / vis=false {len(vis_f)} / 读不到 {len(vis_n)}'
              f' ｜ opacity>0 {len(op_pos)}')
        return {'t': len(vis_t), 'f': len(vis_f), 'n': len(vis_n), 'op': len(op_pos)}

    st = summarize(rows, '静止态')

    print(f'\n静止态明细（前 12 个）：')
    print(f'  {"id":<18}{"vis":>7}{"op":>9}{"inCanvas":>10}{"w×h":>16}')
    for r in rows[:12]:
        vis = 'null' if r['vis'] is None else str(r['vis'])
        op = 'n/a' if r['op'] is None else f'{r["op"]:.3f}'
        inc = 'null' if r['inCanvas'] is None else str(r['inCanvas'])
        wh = f'{r["w"]:.1f}x{r["h"]:.1f}' if r['w'] is not None else 'n/a'
        print(f'  {r["id"]:<18}{vis:>7}{op:>9}{inc:>10}{wh:>16}')

    # ---------- ② 播对应动作 ----------
    print('\n' + '=' * 96)
    print('【关键测量】播各动作时 Touch* 的 vis 是否变化')
    print('=' * 96)

    tests = []
    for g in ['login', 'main_1', 'idle1', 'idle3', 'touch_idle2', 'touch_idle9',
              'touch_drag1', 'touch_drag3', 'home', 'mission']:
        if g in groups:
            tests.append(g)

    results = {}
    for g in tests[:10]:
        ev(f"(()=>{{try{{const L=(typeof l2State!=='undefined')?l2State:null;"
           f"L.app.stage.children[0].internalModel.motionManager.startMotion('{g}',0,3);"
           f"}}catch(e){{}} return 1;}})()", 20)
        time.sleep(2.2)
        s = collect(ws, mid, ev, g)
        if not s.get('ready'):
            print(f'  {g:<18} 读取失败')
            continue
        d = {r['id']: r for r in s['rows']}
        changed = []
        for r0 in rows:
            r1 = d.get(r0['id'])
            if not r1:
                continue
            if r0['vis'] != r1['vis']:
                changed.append((r0['id'], r0['vis'], r1['vis']))
        results[g] = {'rows': s['rows'], 'changed': changed}
        n_t = sum(1 for r in s['rows'] if r['vis'] is True)
        n_f = sum(1 for r in s['rows'] if r['vis'] is False)
        print(f'  {g:<18} vis=true {n_t:>3} / false {n_f:>3}  '
              f'与静止态相比变化 {len(changed)} 个', end='')
        if changed:
            print(f'  ← {[(c[0], c[1], c[2]) for c in changed[:4]]}')
        else:
            print()

    # ---------- ③ 汇总判定 ----------
    print('\n' + '=' * 96)
    print('【判定】')
    print('=' * 96)
    any_changed = any(r['changed'] for r in results.values())
    all_false = st['t'] == 0 and st['f'] == len(rows)
    all_true = st['f'] == 0 and st['t'] == len(rows)

    print(f'  静止态：vis=true {st["t"]} / false {st["f"]} / 读不到 {st["n"]}')
    print(f'  播放中是否出现过变化：{"是" if any_changed else "否"}')
    print()
    if all_true and not any_changed:
        print('  ⇒ **标记件恒 vis=true，visible 不能做可点判据**')
        print('     B 阶段应改用「下标最大者胜」+ 其他真源，不要用 visible')
    elif all_false:
        print('  ⇒ **标记件恒 vis=false**，visible 做判据会全灭')
        print('     ⇒ 说明游戏侧的 enabled 不取自这个值，链路还有一环没对上')
    elif any_changed:
        print('  ⇒ ✅ **vis 随动作变化 ⇒ visible 就是正确判据**')
        print('     可解决用户原始问题（移出画面后不可点）')
    else:
        print('  ⇒ 混合状态，需逐个看明细')

    with open(os.path.join(ROOT, '.diag', f'a1_vis_{a.model}.json'), 'w', encoding='utf-8') as f:
        json.dump({'model': a.model, 'static': rows, 'results': results,
                   'summary': st}, f, ensure_ascii=False, indent=1)

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
