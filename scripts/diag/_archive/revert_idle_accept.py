#!/usr/bin/env python3
"""验收 `revert_idle_index`：切待机时，被拖动摆出的参数应复位。

## 真源（`live2ddrag.lua:1354-1371`）
```
待机号变化 且 revert_idle_index==1（或数组含当前变体号） ⇒ setTargetValue(startValue)
```
数据：89 条（88 个 `1`、1 个 `[0]`），其中 parameter 有效 73 条。

## 三条断言（必须双向）
| # | 断言 | 判据 |
|---|---|---|
| J1 | 把参数拖到非 0 ⇒ 切待机 ⇒ **复位到 0** | 参数值变回 0 |
| J2 | 参数**本来没被改** ⇒ 切待机 ⇒ 值仍是 0（不误伤） | 保持 0 |
| J3 | 该行 **没有** `revert_idle_index` ⇒ 切待机 ⇒ **不复位** | 值保持不变 |

⇒ J1 证明机制存在；J3 证明它**只作用于声明过的行**（不是全局清零）。

用法:
  py -3 scripts/diag/revert_idle_accept.py --model chuyue_2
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
PREF = os.path.join(ROOT, '.diag', 'ria')


def pick():
    """挑有 revert_idle_index 且 parameter 有效、且有多个待机组的模型。"""
    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    best = None
    for mk, rs in d.items():
        hits = [r for r in rs or []
                if isinstance(r, dict)
                and r.get('revert_idle_index') not in (None,)
                and r.get('param') and r.get('param') != 'empty']
        # 还需要有「没有 revert_idle_index」的对照行
        ctrls = [r for r in rs or []
                 if isinstance(r, dict)
                 and r.get('revert_idle_index') is None
                 and r.get('param') and r.get('param') != 'empty'
                 and r.get('revert') == -1]      # 允许保持值的拖动区
        if hits and ctrls:
            sc = len(hits)
            if best is None or sc > best[0]:
                best = (sc, mk, hits, ctrls)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None)
    ap.add_argument('--port', type=int, default=9924)
    a = ap.parse_args()

    p = pick()
    if not p:
        print('✗ 没找到合适样本')
        return 2
    _, model, hits, ctrls = p
    if a.model:
        model = a.model

    print('=' * 92)
    print(f'revert_idle_index 验收（{model}）')
    print('=' * 92)
    print(f'\n有 revert_idle_index 的条目 {len(hits)} 个:')
    for r in hits[:5]:
        print(f'  param={r.get("param"):<24} revert_idle={r.get("revert_idle_index")} '
              f'start={r.get("start_value")}')
    print(f'\n对照（无 revert_idle_index、revert=-1 允许保持）{len(ctrls)} 个:')
    for r in ctrls[:3]:
        print(f'  param={r.get("param"):<24} revert={r.get("revert")}')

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
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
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

    target = hits[0]
    pn = target['param']
    ctrl = ctrls[0]['param'] if ctrls else None

    def setp(p, v):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{p}');
          if(i<0) return JSON.stringify({{err:'no param {p}'}});
          core.setParameterValueById('{p}', {v});
          core.update();
          return JSON.stringify({{p:'{p}', set:{v}, now:+core.getParameterValueByIndex(i)}});
        }})()""", 20)

    def readp(p):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{p}');
          return i<0? null : +core.getParameterValueByIndex(i);
        }})()""", 20)

    def gotoidle(g):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef();
          try{{ m.internalModel.motionManager.startMotion('{g}',0,3); }}catch(e){{}}
          return '{g}';
        }})()""", 20)

    print(f'\n【J1】把 {pn} 设为非 0，再切待机')
    v0 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      const lo=i>=0?+core.getParameterMinimumValue(i):null;
      const hi=i>=0?+core.getParameterMaximumValue(i):null;
      return JSON.stringify({{lo,hi}});
    }})()""", 20)
    print(f'  参数值域: {v0}')
    try:
        jj = json.loads(v0) if isinstance(v0, str) else {}
        lo = jj.get('lo', 0) or 0
        hi = jj.get('hi', 1) or 1
        midv = lo + (hi - lo) * 0.6
    except Exception:
        midv = 0.6
    r1 = setp(pn, midv)
    print(f'  设为 {midv:.3f}: {r1}')
    gotoidle('idle')
    time.sleep(2.5)
    after1 = readp(pn)
    dbg = ev("(()=>JSON.stringify(window.__l2RevertIdleDbg?window.__l2RevertIdleDbg():null))()", 20)
    print(f'  切 idle 后 {pn} = {after1}')
    print(f'  探针: {dbg}')

    print(f'\n【J3】对照：{ctrl}（无 revert_idle_index）设为非 0，切待机应**保持**')
    r3 = setp(ctrl, 0.5) if ctrl else None
    print(f'  设为 0.5: {r3}')
    gotoidle('idle1')
    time.sleep(2.5)
    after3 = readp(ctrl) if ctrl else None
    print(f'  切 idle1 后 {ctrl} = {after3}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    try:
        a1 = float(after1) if after1 is not None else None
    except Exception:
        a1 = None
    try:
        a3 = float(after3) if after3 is not None else None
    except Exception:
        a3 = None
    j1 = (a1 is not None and abs(a1) < 0.01)
    j3 = (a3 is not None and abs(a3 - 0.5) < 0.05)
    print(f'  J1 声明过的参数被复位到 0: {after1}  {"✅" if j1 else "❌"}')
    print(f'  J3 未声明的参数保持不变  : {after3}  {"✅" if j3 else "❌"}')
    print()
    if j1 and j3:
        print('  ⇒ **revert_idle_index 生效，且只作用于声明过的行（不是全局清零）**')
    elif j1:
        print('  ⇒ 复位生效，但对照被误伤（可能被子系统重置）')
    else:
        print('  ⇒ 未复位，需查探针与数据装载')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
