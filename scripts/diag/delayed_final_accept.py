#!/usr/bin/env python3
"""delayed 最终验收：按真源「触发源动作 → 等 time → 待机号匹配 → 写」完整链路。

## 数据（`feiteliedadi_3`）
```
TouchDrag4 → action=touch_idle4 → delayed idle=3, time=0
    target: drag15=0 drag16=1 drag17=1 drag18=0
TouchDrag1 → action=touch_idle1 → delayed idle=4, time=1
    target: drag15=0 drag16=1 drag17=1 drag18=0
TouchDrag6 → action=touch_idle2 → delayed idle=0, time=1
    target: drag15=1 drag16=0 drag17=0 drag18=0
```
⇒ **不同源动作 + 不同待机号 ⇒ 不同目标组合。**

## 三条断言
| # | 断言 |
|---|---|
| F1 | 播 `touch_idle4` 落回 `idle3` ⇒ 写成 `0/1/1/0` |
| F2 | 播 `touch_idle2` 落回 `idle`（=0）⇒ 写成 `1/0/0/0` |
| F3 | F1 与 F2 结果**不同** ⇒ 机制有区分力 |

## 关键：必须让动作落回正确待机组
`touch_idle4` 播完会落回某个 idle 组（由 `fallback_idle` 决定），
若落回的不是 `idle3`，则 idle 号不匹配 ⇒ 不写。
所以测试要**显式强制切到目标待机组**。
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
PREF = os.path.join(ROOT, '.diag', 'dly4')
TARGETS = ['touch_drag15', 'touch_drag16', 'touch_drag17', 'touch_drag18']


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('delayed_final_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliedadi_3')
    ap.add_argument('--port', type=int, default=9906)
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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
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
    time.sleep(2)

    print('=' * 90)
    print(f'delayed 最终验收（{a.model}）')
    print('=' * 90)

    def read_vals():
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const o={{}};
          for(const pn of {json.dumps(TARGETS)}){{
            try{{ const i=core.getParameterIndex(pn);
                  o[pn]= i>=0? +core.getParameterValueByIndex(i) : null; }}catch(e){{ o[pn]=null; }}
          }}
          return JSON.stringify(o);
        }})()""", 20)

    def cycle(srcAction, idleGroup, wait):
        """播源动作 → 等它播完 → 切到目标待机组 → 等 time 秒 → 读"""
        ev(f"""(()=>{{const m=window.__l2ModelRef();
               try{{m.internalModel.motionManager.startMotion('{srcAction}',0,3);}}catch(e){{}} return 1;}})()""", 20)
        time.sleep(3)                      # 等源动作播完
        ev(f"""(()=>{{const m=window.__l2ModelRef();
               try{{m.internalModel.motionManager.startMotion('{idleGroup}',0,3);}}catch(e){{}} return 1;}})()""", 20)
        time.sleep(wait)
        return read_vals()

    print(f'\n【F1】touch_idle4 → 落 idle3 → 等 2s')
    print(f'  期望: drag15=0 drag16=1 drag17=1 drag18=0')
    r1 = cycle('touch_idle4', 'idle3', 2.5)
    print(f'  实测: {r1}')

    print(f'\n【F2】touch_idle2 → 落 idle(0) → 等 2s')
    print(f'  期望: drag15=1 drag16=0 drag17=0 drag18=0')
    r2 = cycle('touch_idle2', 'idle', 2.5)
    print(f'  实测: {r2}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d1 = d2 = {}
    print(f'  touch_idle4 组: {json.dumps(d1)}')
    print(f'  touch_idle2 组: {json.dumps(d2)}')
    diff = any(abs((d1.get(k) if d1.get(k) is not None else 0)
                   - (d2.get(k) if d2.get(k) is not None else 0)) > 0.01 for k in TARGETS)
    print()
    print(f'  F1/F2 结果不同: {"✅ 判据有区分力" if diff else "⚠️ 相同（判据或数据没生效）"}')
    print()
    print('  对照真源期望：')
    print('    touch_idle4(idle=3) → 0/1/1/0')
    print('    touch_idle2(idle=0) → 1/0/0/0')
    ok1 = (d1.get('touch_drag15')==0 and d1.get('touch_drag16')==1
           and d1.get('touch_drag17')==1 and d1.get('touch_drag18')==0)
    ok2 = (d2.get('touch_drag15')==1 and d2.get('touch_drag16')==0
           and d2.get('touch_drag17')==0 and d2.get('touch_drag18')==0)
    print(f'    F1 与期望一致: {"✅" if ok1 else "❌"}')
    print(f'    F2 与期望一致: {"✅" if ok2 else "❌"}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
