#!/usr/bin/env python3
"""诊断 delayed 机制为什么「两组待机得到相同结果」。

## 三个候选原因
| # | 原因 | 如何判 |
|---|---|---|
| A | `_idleIdx` 推导失败（`idle` 没被识别为 0）| 打印每帧的 cg 与推导值 |
| B | 8 秒窗口内 `_dlCountTime` 不重置 ⇒ 一直写同一组 | 打印 t0 与 active 的时间线 |
| C | 第二次测试时条件根本没进（`_playing` 恒 true）| 打印 _playing |

## 判据
逐帧记录 (cg, idleIdx, playing, active, t0, 目标参数值)，看第二段时到底发生了什么。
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
PREF = os.path.join(ROOT, '.diag', 'dly3')
TARGETS = ['touch_drag15', 'touch_drag16', 'touch_drag17', 'touch_drag18']


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('delayed_timeline'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliedadi_3')
    ap.add_argument('--port', type=int, default=9904)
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
    print(f'delayed 时序诊断（{a.model}）')
    print('=' * 94)

    PROBE = f"""(()=>{{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const im=m?m.internalModel:null;
      const core=im?im.coreModel:null;
      const cg=im&&im.motionManager&&im.motionManager.state?im.motionManager.state.currentGroup:null;
      const st=window.__l2DelayedState?window.__l2DelayedState():null;
      const vals={{}};
      if(core) for(const pn of {json.dumps(TARGETS)}){{
        try{{ const i=core.getParameterIndex(pn);
              vals[pn]= i>=0? +core.getParameterValueByIndex(i) : null; }}catch(e){{ vals[pn]=null; }}
      }}
      return JSON.stringify({{cg, st, vals}});
    }})()"""

    def line(tag):
        v = ev(PROBE, 20)
        try:
            d = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            d = {}
        st = d.get('st') or {}
        vals = d.get('vals') or {}
        vs = ' '.join(f'{k.replace("touch_drag","d")}={vals.get(k)}' for k in TARGETS)
        print(f'  {tag:<16} cg={str(d.get("cg")):<14} active={str(st.get("active")):<6} '
              f't0={str(st.get("t0")):<10} {vs}')

    print('\n【时序】')
    line('初始')
    print('\n  → 播 touch_idle4')
    ev("(()=>{const m=window.__l2ModelRef();"
       "try{m.internalModel.motionManager.startMotion('touch_idle4',0,3);}catch(e){} return 1;})()", 20)
    for i in range(8):
        time.sleep(1)
        line(f'播后 {i+1}s')

    print('\n  → 强制切 idle4')
    ev("(()=>{const m=window.__l2ModelRef();"
       "try{m.internalModel.motionManager.startMotion('idle4',0,3);}catch(e){} return 1;})()", 20)
    for i in range(5):
        time.sleep(1)
        line(f'idle4 {i+1}s')

    print('\n  → 强制切 idle（=idle0）')
    ev("(()=>{const m=window.__l2ModelRef();"
       "try{m.internalModel.motionManager.startMotion('idle',0,3);}catch(e){} return 1;})()", 20)
    for i in range(6):
        time.sleep(1)
        line(f'idle0 {i+1}s')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  看上面「idle4」与「idle0」两段的 active / t0 / 参数值：
  · 若 idle0 段 active 一直 True ⇒ 说明「在播」判定错了（idle 被当成非待机组）
  · 若 idle0 段 t0 仍是 idle4 段的旧值 ⇒ 说明计时没重置
  · 若 idle0 段参数值没变 ⇒ 说明写根本没发生（或被子系统还原）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
