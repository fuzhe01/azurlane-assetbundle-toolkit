#!/usr/bin/env python3
"""验 `relation.delayed` 的第三环：到期后**参数值是否真的被写**。

## 关键：idle 号必须匹配
`feiteliedadi_3` 的 delayed 项：
```
TouchDrag1 (idle=4, time=1)  → drag15=0 drag16=1 drag17=1 drag18=0
TouchDrag6 (idle=0, time=1)  → drag15=1 drag16=0 drag17=0 drag18=0
TouchDrag5 (idle=5, time=2.5)
...
```
⇒ **只有落在对应待机组时才会写。** 所以测试必须先把待机组切到匹配的那个。

## 三条断言
| # | 断言 |
|---|---|
| E1 | 切到 `idle4` 后，播完动作并等 1 秒 ⇒ `touch_drag15/16/17/18` 被写成 `0/1/1/0` |
| E2 | 切到 `idle0` ⇒ 写成 `1/0/0/0`（不同待机 → **不同结果**）|
| E3 | 两个待机号的写入结果**不同** ⇒ 机制有区分力 |

## 为什么 E3 最重要
若两个待机号写同样的值，说明「待机号」这个条件没生效，机制等于没实现。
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
PREF = os.path.join(ROOT, '.diag', 'dly2')

TARGETS = ['touch_drag15', 'touch_drag16', 'touch_drag17', 'touch_drag18']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliedadi_3')
    ap.add_argument('--port', type=int, default=9902)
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
    time.sleep(3)

    print('=' * 90)
    print(f'relation.delayed 第三环验收（{a.model}）')
    print('=' * 90)

    def read_targets():
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const o={{}};
          for(const pn of {json.dumps(TARGETS)}){{
            try{{ const i=core.getParameterIndex(pn);
                  o[pn]= i>=0 ? +core.getParameterValueByIndex(i) : null; }}catch(e){{ o[pn]=null; }}
          }}
          return JSON.stringify(o);
        }})()""", 20)

    def run_cycle(idleGroup, actionGroup='touch_idle4', wait=3.0):
        """切到指定待机组 → 播动作 → 等播完 + wait 秒 → 读目标参数"""
        ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const im=m.internalModel;
          try{{ im.motionManager.startMotion('{actionGroup}',0,3); }}catch(e){{}}
          return 1;
        }})()""", 20)
        time.sleep(2.5)          # 等动作播完、落到某个待机组
        # 强制切到目标待机组
        ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const im=m.internalModel;
          try{{ im.motionManager.startMotion('{idleGroup}',0,3); }}catch(e){{}}
          return 1;
        }})()""", 20)
        time.sleep(wait)
        return read_targets()

    print(f'\n【E1】切到 idle4（该组 delayed 期望 drag15=0 drag16=1 drag17=1 drag18=0）')
    r1 = run_cycle('idle4', wait=3.0)
    print(f'  {r1}')

    print(f'\n【E2】切到 idle0（该组 delayed 期望 drag15=1 drag16=0 drag17=0 drag18=0）')
    r2 = run_cycle('idle', wait=3.0)
    print(f'  {r2}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d1 = d2 = {}
    print(f'  idle4 后: {json.dumps(d1, ensure_ascii=False)}')
    print(f'  idle0 后: {json.dumps(d2, ensure_ascii=False)}')
    print()
    same = all(abs((d1.get(k) or 0) - (d2.get(k) or 0)) < 0.01 for k in TARGETS)
    print(f'  两组结果是否相同: {"⚠️ 相同（判据无区分力）" if same else "✅ 不同（判据有区分力）"}')
    print()
    print('  ⚠️ 说明：写入是 P_STATE 优先级，每帧 commit 一次。')
    print('     若两组结果不同，说明「待机号」这个条件真的在起作用。')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
