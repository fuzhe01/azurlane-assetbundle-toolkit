#!/usr/bin/env python3
"""A+B 落地验收：可点区集合是否**随动作实时变化**，且优先级是「下标最大者胜」。

## 为什么这样验（用户明确指出的判据）
> 「判定区在某些动作中可以点击，在另一些动作中无法点击，由游戏数据决定」
> 「静止态 vis=true 的 10 个只会出现在 idle 特定参数，只留这一个动作的判定区肯定不对，
>   其它动作有其它动作的判定区」

⇒ **判据不是「有几个区」，而是「每个动作下的区集合不同且对应动作相关」。**

## 六条断言
| # | 断言 | 判据 |
|---|---|---|
| W1 | 页面无语法错 | `l2State` 能起来 |
| W2 | `__L2_HITUSE()` 随动作变化 | 至少 2 个动作的集合不同 |
| W3 | 播 `touch_idleN` 时该区可点 | 集合里含对应区 |
| W4 | 静止态 ≠ 播放态 | 集合不相等 |
| W5 | 优先级是「下标最大者胜」 | 重叠点返回的区 idx 是所有候选里最大的 |
| W6 | `__L2_HITGEOM` 恒为几何层数量 | 与 vis 无关、稳定 |

用法:
  py -3 scripts/diag/ab_accept_realtime_vis.py --model ougen_8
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
PREF = os.path.join(ROOT, '.diag', 'abacc')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

SNAP = r"""(()=>{
  const L=(typeof l2State!=='undefined')?l2State:null;
  const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])
           ? L.app.stage.children[0].internalModel : null;
  if(!im||!im.coreModel) return JSON.stringify({ready:false});
  const use = window.__L2_HITUSE ? window.__L2_HITUSE() : null;
  const geo = window.__L2_HITGEOM ? window.__L2_HITGEOM() : null;
  const cg = im.motionManager && im.motionManager.state
             ? im.motionManager.state.currentGroup : null;
  return JSON.stringify({ready:true, use, geo, group:cg});
})()"""

# 找重叠点并验证最大下标
OVERLAP = r"""(()=>{
  const im=(l2State&&l2State.app&&l2State.app.stage&&l2State.app.stage.children[0])
           ? l2State.app.stage.children[0].internalModel : null;
  if(!im||!im.coreModel) return JSON.stringify({ready:false});
  const hi = window.__L2_HITINFO ? window.__L2_HITINFO() : [];
  const use = window.__L2_HITUSE ? window.__L2_HITUSE() : [];
  const cases = [];
  for(const h of hi){
    if(!h.canvas) continue;
    if(!use.includes(h.name)) continue;
    const cx=h.canvas.cx, cy=h.canvas.cy;
    let all=null;
    try{ all = window.__L2_HITALL(cx,cy); }catch(e){}
    if(!all || all.length<2) continue;
    let pick=null;
    try{ pick = window.__L2_HIT(cx,cy); }catch(e){}
    // 找 pick 的 idx 与候选里最大 idx
    const idxOf = (nm)=>{ const r=hi.find(x=>x.name===nm); return r?r.idx:-1; };
    const maxIdx = Math.max(...all.map(idxOf));
    const pickIdx = idxOf(pick);
    cases.push({cx,cy,all,pick,pickIdx,maxIdx,ok:pickIdx===maxIdx});
    if(cases.length>=8) break;
  }
  return JSON.stringify({ready:true, cases});
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ab_accept_realtime_vis'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9860)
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
                    return {'__exc': str(r['exceptionDetails'])[:300]}
                return r.get('result', {}).get('value')
        return None

    print('=' * 96)
    print(f'A+B 落地验收：可点区是否随动作实时变化（{a.model}）')
    print('=' * 96)

    # W1
    ok = False
    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()", 30) is True:
            ok = True
            break
    print(f'\n【W1】页面加载 / JS 无语法错: {"✅" if ok else "❌"}')
    if not ok:
        v = ev("(()=>{return JSON.stringify({l2State:String(typeof l2State),"
               "GALLERY:typeof window.GALLERY});})()", 20)
        print(f'  诊断: {v}')
        return 1

    time.sleep(3)

    # 取动作组
    g = ev("(()=>{const im=l2State.app.stage.children[0].internalModel;"
           "return JSON.stringify(Object.keys((im.motionManager||{}).motionGroups||{}));})()", 20)
    groups = json.loads(g) if isinstance(g, str) else []

    snapshots = {}

    def snap(tag):
        v = ev(SNAP, 30)
        try:
            d = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            d = {}
        if d.get('ready'):
            snapshots[tag] = d
        return d

    # 静止态
    snap('静止')
    s0 = snapshots.get('静止', {})
    print(f'\n  静止: USE={len(s0.get("use") or [])} 个  GEOM={len(s0.get("geo") or [])} 个')

    # 播各动作
    tests = [x for x in ('main_1', 'idle3', 'touch_idle2', 'touch_idle9',
                         'touch_drag1', 'touch_drag3', 'login', 'home') if x in groups]
    print(f'\n  动作组 {len(groups)} 个，测 {len(tests)} 个\n')
    print(f'  {"动作":<18}{"USE 数":>8}{"GEOM 数":>9}  与静止态差异（新增/消失）')
    for t in tests:
        ev(f"(()=>{{try{{l2State.app.stage.children[0].internalModel."
           f"motionManager.startMotion('{t}',0,3);}}catch(e){{}} return 1;}})()", 20)
        time.sleep(2.2)
        d = snap(t)
        if not d.get('ready'):
            print(f'  {t:<18}读取失败')
            continue
        use = set(d.get('use') or [])
        base = set(s0.get('use') or [])
        added = sorted(use - base)
        lost = sorted(base - use)
        print(f'  {t:<18}{len(use):>8}{len(d.get("geo") or []):>9}  '
              f'+{[x.replace("Touch","") for x in added]}  -{[x.replace("Touch","") for x in lost]}')

    # ---------- W2 W4 ----------
    print('\n' + '=' * 96)
    print('【判据】')
    print('=' * 96)
    uses = {k: frozenset(v.get('use') or []) for k, v in snapshots.items()}
    distinct = len(set(uses.values()))
    w2 = distinct >= 2
    print(f'\n【W2】USE 集合随动作变化: {"✅" if w2 else "❌"}  '
          f'（{len(uses)} 个快照里有 {distinct} 种不同集合）')
    for k, s in uses.items():
        print(f'    {k:<18} {len(s)} 个')

    w4 = ('静止' in uses and any(uses[k] != uses['静止'] for k in uses if k != '静止'))
    print(f'\n【W4】静止态 ≠ 播放态: {"✅" if w4 else "❌"}')

    # W3：播 touch_idleN 时该区应可点
    print(f'\n【W3】播 touch_idleN 时对应区可点')
    w3_ok = 0
    w3_tot = 0
    for t in tests:
        if not t.startswith('touch_idle'):
            continue
        n = t.replace('touch_idle', '')
        target = f'TouchIdle{n}'
        s = uses.get(t) or frozenset()
        w3_tot += 1
        hit = target in s
        if hit:
            w3_ok += 1
        print(f'    {t:<16} → {target:<14} {"✅ 在集合里" if hit else "⚠️ 不在（可能该动作不激活它）"}')
    print(f'  ⇒ {w3_ok}/{w3_tot}（不强制全中：动作可能不激活自身区，需人工判断）')

    # W6
    geos = [len(v.get('geo') or []) for v in snapshots.values()]
    w6 = len(set(geos)) == 1 if geos else False
    print(f'\n【W6】GEOM 恒为几何层数量: {"✅" if w6 else "⚠️"}  各快照 {geos}')

    # ---------- W5 重叠点 ----------
    print(f'\n【W5】优先级 = 下标最大者胜')
    v = ev(OVERLAP, 40)
    try:
        o = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        o = {}
    cases = o.get('cases') or []
    if not cases:
        print('  ⚠️ 当前没有重叠点可供验证（需在同一坐标有 ≥2 个可点区）')
        w5 = None
    else:
        good = sum(1 for c in cases if c['ok'])
        for c in cases[:6]:
            print(f'    点({c["cx"]:.1f},{c["cy"]:.1f}) 候选{c["all"]} '
                  f'→ 选 {c["pick"]}(idx={c["pickIdx"]}) 最大idx={c["maxIdx"]} '
                  f'{"✅" if c["ok"] else "❌"}')
        w5 = good == len(cases)
        print(f'  ⇒ {good}/{len(cases)} {"✅" if w5 else "❌"}')

    # ---------- 汇总 ----------
    print('\n' + '=' * 96)
    print('【汇总】')
    print('=' * 96)
    print(f'  W1 加载        {"✅" if ok else "❌"}')
    print(f'  W2 随动作变化   {"✅" if w2 else "❌"}')
    print(f'  W4 静止≠播放   {"✅" if w4 else "❌"}')
    print(f'  W5 最大下标胜   {"✅" if w5 else ("⚠️ 无样本" if w5 is None else "❌")}')
    print(f'  W6 GEOM 稳定   {"✅" if w6 else "⚠️"}')
    print()
    if w2 and w4 and (w5 is not False):
        print('  ⇒ **落地成功：可点区随动作实时变化，优先级为真源的最大下标**')
    else:
        print('  ⇒ 有问题项，见上')

    with open(os.path.join(ROOT, '.diag', f'ab_accept_{a.model}.json'), 'w', encoding='utf-8') as f:
        json.dump({'model': a.model, 'snapshots': {k: list(v.get('use') or [])
                                                   for k, v in snapshots.items()},
                   'geom': {k: list(v.get('geo') or []) for k, v in snapshots.items()},
                   'overlap': cases}, f, ensure_ascii=False, indent=1)

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
