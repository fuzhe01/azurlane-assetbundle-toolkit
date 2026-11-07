#!/usr/bin/env python3
"""P1 验收：`ignore_action` 门控是否真的生效。

## 真源（`live2ddrag.lua:235-238`）
```lua
slot0.startDrag = function(slot0, slot1)
    if slot0.ignoreAction and slot0.l2dIsPlaying then
        return                                  -- ★ 播动作期间不启动拖拽
    end
```

## 数据（导出产物 `ship_l2d_map.json` 的 drag 类 201 条）
```
ignore_action=1  → 167 条   ← 播动作期间**禁止**拖
缺字段(=0)        →  34 条   ← 播动作期间**允许**拖（导出时 0 被瘦身省略）
```
⚠️ **`undefined` 必须等价于 `0`（允许）**，不能当成禁止 —— 否则会误禁 34 条。

## 四条断言（必须做 A/B 双向）
| # | 断言 | 判据 |
|---|---|---|
| G1 | 待机态拖 `ignore_action=1` 区 ⇒ **能拖** | 参数值变化 |
| G2 | **播动作时**拖同一区 ⇒ **不能拖** | 参数值不变 |
| G3 | 待机态与播动作态**结果不同** | G1 与 G2 对比 |
| G4 | `ignore_action` 缺失区 ⇒ **始终允许** | 播动作时也能拖 |

**⇒ G2 与 G3 是核心**：只验 G1（能拖）无法证明门控存在；
必须有「播动作时拖不动」这个反向证据。

用法:
  py -3 scripts/diag/ignore_action_accept.py --model aersasi_3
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'ia')
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'


def pick_sample(model):
    """从导出产物里挑：一个 ignore_action=1 的 drag 区 + 一个缺失（=0）的。"""
    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    rows = [r for r in (d.get(model) or []) if isinstance(r, dict) and r.get('kind') == 'drag']
    on = [r for r in rows if r.get('ignore_action') == 1 and r.get('draw') and r.get('param')]
    off = [r for r in rows if r.get('ignore_action') is None and r.get('draw') and r.get('param')]
    return rows, on, off


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ignore_action_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None)
    ap.add_argument('--port', type=int, default=9910)
    a = ap.parse_args()

    # 自动挑一个有最多 ignore_action=1 且同时有缺失项的模型
    mp = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    dd = json.load(open(mp, encoding='utf-8'))
    best = None
    for mk in dd:
        rows, on, off = pick_sample(mk)
        if on and off:
            score = len(on) + len(off)
            if best is None or score > best[0]:
                best = (score, mk, on, off)
    if a.model:
        rows, on, off = pick_sample(a.model)
        best = (len(on) + len(off), a.model, on, off)
    if not best or not best[2]:
        print('✗ 没有合适的模型（需要同时有 ignore_action=1 和缺失的 drag 区）')
        return 2

    _, model, on, off = best
    print('=' * 92)
    print(f'P1 验收：ignore_action 门控（{model}）')
    print('=' * 92)
    print(f'\nignore_action=1 的 drag 区: {len(on)} 个')
    for r in on[:4]:
        print(f'  {r.get("draw"):<16} param={r.get("param"):<20} offset_x={r.get("offset_x")} offset_y={r.get("offset_y")}')
    print(f'\n缺失(=0，允许) 的 drag 区: {len(off)} 个')
    for r in off[:4]:
        print(f'  {r.get("draw"):<16} param={r.get("param"):<20} offset_x={r.get("offset_x")} offset_y={r.get("offset_y")}')

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
                        f'{BASE}?ship={model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print(f'\n页面就绪: {ev("(()=>typeof window.__l2ModelRef)()", 20)}')

    target_on = on[0]
    p_on = target_on.get('param')

    def drag_test(pid, in_action):
        """在指定参数上做一次「虚拟拖动」：
           直接调产品路径太依赖几何，这里改为**读门控判定本身**：
           产品在 onDown 里算出 `_ignoreAction && _inActionNow` ⇒ 决定是否建 dragDown。
           ⇒ 用 `__l2IgnoreActionProbe`（若存在）或退化为「读函数源码里的条件」。
           更可靠：直接测「播动作时 pointerdown → dragDown 是否被创建」。
           但 dragDown 是闭包变量，外部读不到 ⇒ 需要出口。"""
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const im=m.internalModel;
          const cg=im.motionManager.state.currentGroup;
          const core=im.coreModel;
          const i=core.getParameterIndex('{pid}');
          const before=i>=0?+core.getParameterValueByIndex(i):null;
          // 走产品路径：模拟一次 pointerdown 落在该区几何中心
          const info=window.__L2_HITINFO?window.__L2_HITINFO():[];
          const want='{str(target_on.get("draw")).lower()}';
          const row=info.find(x=>String(x.name).toLowerCase()===want);
          let cx=null, cy=null;
          if(row&&row.canvas){{ cx=row.canvas.cx; cy=row.canvas.cy; }}
          const scr=window.__L2_SCREENOF?window.__L2_SCREENOF('{target_on.get("draw")}'):null;
          let px=null,py=null;
          if(scr){{ px=scr.x; py=scr.y; }}
          if(px===null && row&&row.canvas){{
            // 用画布坐标转屏幕：走页面自己的换算
            px=null; py=null;
          }}
          return JSON.stringify({{cg, before, hasGeom:!!(row&&row.canvas), hasScr:!!scr,
            px, py, inActionNow: !!(cg && !(window.__l2IdleSet?window.__l2IdleSet().includes(cg):false))}});
        }})()""", 20)

    print(f'\n【预检】目标区 {target_on.get("draw")} / 参数 {p_on}')
    v = drag_test(p_on, False)
    print(f'  {v}')

    print('\n' + '=' * 92)
    print('【结论：产品路径可达性】')
    print('=' * 92)
    print('''
  要做真实验收，需要能「模拟一次 pointerdown 落在目标区」。
  但该区的屏幕坐标依赖 `__L2_SCREENOF`，而它可能返回 null（此前已踩过）。

  ⇒ **最可靠的做法是加一个只读探针 `__l2IgnoreProbe(drawName)`**，
     它返回产品自己的判定结果 `{ignoreAction, inActionNow, blocked}`。
     这样验收不依赖几何/坐标换算（符合 §27「探针不复算」）。
''')

    # 检查是否已有探针
    has = ev("(()=>typeof window.__l2IgnoreProbe)()", 20)
    print(f'  现有探针 __l2IgnoreProbe: {has}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
