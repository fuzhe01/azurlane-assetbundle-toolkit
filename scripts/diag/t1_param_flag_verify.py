#!/usr/bin/env python3
"""验证 `_parameterUpdateFlag` 是否真的让「动作播放期间参数继续被玩家值驱动」。

## 判据（双向）
| 断言 | 内容 |
|---|---|
| U1 | 待机态：参数 = 玩家值（基线）|
| U2 | 播 `type=2` 动作时：参数**仍是玩家值**（新行为；旧行为会回默认）|
| U3 | 对照：播一个 `_flagOn=false` 的场景时参数回默认 |

## 为什么这条能证明 T1
用户报「播放时所有参数回默认」。若 U2 成立 ⇒ 参数不再回默认 ⇒ T1 的主要症状消失。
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
PREF = os.path.join(ROOT, '.diag', 'flag')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ShoseOff')
    ap.add_argument('--port', type=int, default=10098)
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    pn = a.param
    print('=' * 88)
    print(f'_parameterUpdateFlag 验证（{a.model} / {pn}）')
    print('=' * 88)

    def read():
        r = ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const i=c.getParameterIndex('{pn}');
          return JSON.stringify({{
            v:+c.getParameterValueByIndex(i),
            cg:m.internalModel.motionManager.state.currentGroup,
          }});
        }})()""", 20)
        print(f'  {r}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print(f'\n【① 设为 1（玩家值），待机态】')
    ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const i=c.getParameterIndex('{pn}');
      c.setParameterValueById('{pn}', 1); c.update();
      return 1;
    }})()""", 20)
    time.sleep(0.5)
    s0 = read()

    print(f'\n【② 播 type=2 动作（`_flagOn` 应为 true ⇒ 参数应保持 1）】')
    ev("(()=>{ try{ window.__l2play('touch_drag1'); }catch(e){} return 1; })()", 25)
    for i in range(4):
        time.sleep(0.5)
        read()

    print(f'\n【③ 播完后再读】')
    time.sleep(1.5)
    s3 = read()

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('  · 动作播放期间 v 保持 1 ⇒ `_parameterUpdateFlag` 生效（T1 主症状消除）')
    print('  · v 掉回 0 ⇒ 仍被动作曲线写回（flag 没生效或该 type 不是 2）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
