#!/usr/bin/env python3
"""诊断 F2（touch_idle2 → idle0）为什么没写。

## 直接读内部状态
`__l2DelayedState()` 现在返回每组 `{src, active, t0, n}`。
逐帧打印：cg、idleIdx、每组的 active/t0，以及目标参数值。

## 三个候选
| # | 原因 |
|---|---|
| A | `idle` 组的 `_idleIdx` 推导失败（`cg` 可能不是纯 `idle`）|
| B | `TouchDrag6` 那组的 `srcAction` 不是 `touch_idle2`（导出时丢了 action）|
| C | 播 `touch_idle2` 后 `cg` 没变成 `touch_idle2`（被回落覆盖太快）|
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
PREF = os.path.join(ROOT, '.diag', 'dly5')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('delayed_f2_diag'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliedadi_3')
    ap.add_argument('--port', type=int, default=9908)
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

    print('=' * 94)
    print(f'F2 诊断（{a.model}）')
    print('=' * 94)

    # ① 看 __l2DelayedState 的组结构
    v = ev("(()=>JSON.stringify(window.__l2DelayedState?window.__l2DelayedState():null))()", 20)
    print(f'\n【①】组结构')
    try:
        d = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        d = {}
    for g in (d.get('groups') or []):
        print(f'  src={str(g.get("src")):<16} n={g.get("n")} active={g.get("active")} t0={g.get("t0")}')

    PROBE = """(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const im=m?m.internalModel:null;
      const core=im?im.coreModel:null;
      const cg=im&&im.motionManager&&im.motionManager.state?im.motionManager.state.currentGroup:null;
      const st=window.__l2DelayedState?window.__l2DelayedState():null;
      const vals={};
      if(core) for(const pn of ['touch_drag15','touch_drag16','touch_drag17','touch_drag18']){
        try{ const i=core.getParameterIndex(pn);
              vals[pn]= i>=0? +core.getParameterValueByIndex(i) : null; }catch(e){}
      }
      return JSON.stringify({cg, groups:(st&&st.groups)||[], vals});
    })()"""

    def line(tag):
        v = ev(PROBE, 20)
        try:
            x = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            x = {}
        cg = x.get('cg')
        gs = x.get('groups') or []
        gs_s = ' | '.join(f'{str(g.get("src"))[:12]}:{"A" if g.get("active") else "-"}/{g.get("t0")}' for g in gs)
        vs = ' '.join(f'd{k[-2:]}={v}' for k, v in (x.get('vals') or {}).items())
        print(f'  {tag:<14} cg={str(cg):<14} {vs}')
        print(f'                 {gs_s[:150]}')

    print(f'\n【②】播 touch_idle2')
    ev("(()=>{const m=window.__l2ModelRef();"
       "try{m.internalModel.motionManager.startMotion('touch_idle2',0,3);}catch(e){} return 1;})()", 20)
    for i in range(5):
        time.sleep(1)
        line(f'播后{i+1}s')

    print(f'\n【③】强制切 idle（idleIdx 应为 0）')
    ev("(()=>{const m=window.__l2ModelRef();"
       "try{m.internalModel.motionManager.startMotion('idle',0,3);}catch(e){} return 1;})()", 20)
    for i in range(6):
        time.sleep(1)
        line(f'idle{i+1}s')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
