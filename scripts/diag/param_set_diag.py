#!/usr/bin/env python3
"""诊断：为什么 `setParameterValueById('touch_drag4', 5)` 立刻读回 1。

## 候选写入者
| # | 来源 | 判据 |
|---|---|---|
| A | `paramExec` 的 P_BASE/P_STATE 每帧重写 | `__l2ExecDump` 能看 cells |
| B | `_writeDefaults` | 只在该待机变体首次 |
| C | `revert_idle_index` | 只在切待机那一帧 |
| D | 动作曲线（idle 在播）| `currentGroup` 在待机组时曲线会写 |
| E | `__l2CommitLast` 里能看到写入值 | 直接读 |

## 关键
`core.setParameterValueById` 之后**立刻** `getParameterValueByIndex` 读回 —— 
如果同一 evaluate 内就读回旧值，那**不是帧循环覆盖**，而是：
① core 内部钳制（值域限制），或
② 该参数被 `saveParameters/loadParameters` 的存档锁住。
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
PREF = os.path.join(ROOT, '.diag', 't4diag')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('param_set_diag'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiye_10')
    ap.add_argument('--param', default='touch_drag4')
    ap.add_argument('--port', type=int, default=9944)
    a = ap.parse_args()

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
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    pn = a.param
    print('=' * 88)
    print(f'诊断 {a.model} / {pn}')
    print('=' * 88)

    # ① 值域
    v = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      return JSON.stringify({{i, lo:i>=0?+core.getParameterMinimumValue(i):null,
                              hi:i>=0?+core.getParameterMaximumValue(i):null,
                              cur:i>=0?+core.getParameterValueByIndex(i):null}});
    }})()""", 20)
    print(f'\n【①】值域: {v}')

    # ② 同一 evaluate 内 set→读（看是否立刻被改写）
    v2 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      const before=+core.getParameterValueByIndex(i);
      core.setParameterValueById('{pn}', 5);
      const imm=+core.getParameterValueByIndex(i);
      core.update();
      const afterUpd=+core.getParameterValueByIndex(i);
      core.loadParameters();
      const afterLoad=+core.getParameterValueByIndex(i);
      return JSON.stringify({{before, imm, afterUpd, afterLoad}});
    }})()""", 20)
    print(f'\n【②】set→读（值域 {v}）: {v2}')

    # ③ 帧间：设完后等 0.2s 再读
    ev(f"""(()=>{{const m=window.__l2ModelRef();const core=m.internalModel.coreModel;
           core.setParameterValueById('{pn}', 5); return 1;}})()""", 20)
    time.sleep(0.2)
    v3 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      return JSON.stringify({{after200ms:+core.getParameterValueByIndex(i),
        cg:m.internalModel.motionManager.state.currentGroup}});
    }})()""", 20)
    print(f'\n【③】设完后 200ms: {v3}')

    # ④ 看 paramExec cells（谁在写）
    v4 = ev("(()=>JSON.stringify(window.__l2ExecDump?window.__l2ExecDump():{no:true}))()", 20)
    print(f'\n【④】__l2ExecDump: {str(v4)[:400]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · ② 里 imm != 5 ⇒ **core 内部钳制**（值域限制或参数被锁）
  · ② 里 imm == 5 但 afterLoad != 5 ⇒ **loadParameters 复原**（存档机制）
  · ③ 里 after200ms != 5 ⇒ 帧循环有写入者（查 ④ 找是谁）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
