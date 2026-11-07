#!/usr/bin/env python3
"""T6 竞态验证 v2：用**真实帧循环**（不手动 update）。

## 上一版的仪器错误
手动调 `m.internalModel.update(1/60, ...)` 60 次 —— 那只是推进 cubism，
**不触发页面自己的 ticker**（`stateApply` / `costumePins` 重申都在 ticker 里）。
⇒ pins 根本没被重申 ⇒ 测的是一条不存在的路径。

## v2 做法
1. 登记 pin
2. **真实等待**（setTimeout / sleep），让页面 ticker 跑
3. 在真实帧里多次采样（分多次 evaluate，每次隔 100ms）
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
PREF = os.path.join(ROOT, '.diag', 't6b')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t6_race_v2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aerbien_3')
    ap.add_argument('--param', default='touch_drag1')
    ap.add_argument('--port', type=int, default=9972)
    ap.add_argument('--frames', type=int, default=20)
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
                        '--window-size=1200,800',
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
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    pid, mk = a.param, a.model
    print('=' * 88)
    print(f'T6 v2（真实帧循环，{mk} / {pid}，采 {a.frames} 次）')
    print('=' * 88)

    # ① 登记 pin
    ev(f"""(()=>{{
      const PINS=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
      PINS['{mk}']=Object.assign(PINS['{mk}']||{{}}, {{'{pid}': 1}});
      return JSON.stringify({{ok:true, pins:Object.keys(PINS['{mk}'])}});
    }})()""", 20)
    print('  已登记 pin=1')

    # ② 采集：每次真实隔 100ms
    samples = []
    for i in range(a.frames):
        time.sleep(0.1)
        v = ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const ix=c.getParameterIndex('{pid}');
          if(ix<0) return JSON.stringify({{err:1}});
          const sp=c._savedParameters;
          return JSON.stringify({{
            cur:+c.getParameterValueByIndex(ix),
            saved: sp? +sp[ix] : null,
            cg: m.internalModel.motionManager.state.currentGroup,
          }});
        }})()""", 20)
        try:
            samples.append(json.loads(v) if isinstance(v, str) else {})
        except Exception:
            samples.append({})

    print(f'\n  采集 {len(samples)} 次')
    for i, s in enumerate(samples[:10]):
        print(f'    [{i:>2}] cur={s.get("cur")} saved={s.get("saved")} cg={s.get("cg")}')

    cur_vals = sorted({round(s.get('cur') or 0, 3) for s in samples})
    sav_vals = sorted({round(s.get('saved') or 0, 3) for s in samples})
    print(f'\n  cur 不同取值: {cur_vals[:8]}  ({len(cur_vals)} 种)')
    print(f'  saved 不同取值: {sav_vals[:8]}  ({len(sav_vals)} 种)')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    stable = len(cur_vals) <= 2 and len(sav_vals) <= 2
    if stable:
        print('  ⇒ **真实帧循环下值稳定 ⇒ 无竞态**')
    else:
        print('  ⇒ **值在帧间变化 ⇒ 有写入竞争**，需定位写者')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
