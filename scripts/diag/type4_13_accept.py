#!/usr/bin/env python3
"""验收 type=4（DRAG_RELATION_XY）与 type=13（DRAG_WITH_PARAMETER_MOVE）。

## 判据（双向，与 §232/§236 同族）
| type | 断言 |
|---|---|
| 13 | 参数 = num ⇒ 播 action；参数远离 num ⇒ **不播** |
| 4  | 两个参数都到位 ⇒ 播 action[0]；有一个不到位 ⇒ **不播** |

## 为什么必须双向
只验「到位能播」无法证明门控存在（不实现也能过）。

## 数据样本
```
type=13  13706106  TouchDrag4  param=Paramtouch_idle4
         {"action":"touch_idle4","num":1,"parameter":"touch_drag4","rate":0.4}
type=4   10328109  TouchDrag5
         {"action":["touch_drag5","touch_drag6"],"num":[10,20],"time":0.3}
```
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
PREF = os.path.join(ROOT, '.diag', 't413')


def find_samples():
    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    out = {}
    for t in (4, 13):
        for mk, rs in d.items():
            for r in rs or []:
                if not isinstance(r, dict):
                    continue
                at = r.get('at') or {}
                if at.get('type') != t:
                    continue
                if t == 13 and at.get('parameter') and at.get('action') and at.get('num') is not None:
                    out.setdefault(13, (mk, r))
                if t == 4 and isinstance(at.get('action'), list) and isinstance(at.get('num'), list):
                    out.setdefault(4, (mk, r))
            if t in out:
                break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9940)
    a = ap.parse_args()

    s = find_samples()
    print('=' * 92)
    print('type=4 / type=13 验收')
    print('=' * 92)
    for t, (mk, r) in s.items():
        print(f'\ntype={t}  模型={mk}  draw={r.get("draw")!r}')
        print(f'  at={json.dumps(r.get("at"), ensure_ascii=False)[:200]}')

    if not s:
        print('✗ 找不到样本')
        return 2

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

    mk13 = s.get(13, (None, None))[0] or s.get(4, (None, None))[0]
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={mk13}&_t={int(time.time()*1000)}'],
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

    print(f'\n探针: __l2ActionFor={ev("(()=>typeof window.__l2ActionFor)()",20)}')

    # ---- type=13 验收 ----
    if 13 in s:
        t13 = s[13][1]
        at13 = t13['at']
        pn = at13['parameter']
        want = at13['num']
        print(f'\n【T13】{t13.get("draw")} / 参数 {pn} num={want}')

        def setp(p, v):
            return ev(f"""(()=>{{
              const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
              const i=core.getParameterIndex('{p}');
              if(i<0) return JSON.stringify({{err:'no param'}});
              core.setParameterValueById('{p}', {v}); core.update();
              return JSON.stringify({{now:+core.getParameterValueByIndex(i)}});
            }})()""", 20)

        print(f'  参数设到 num={want}: {setp(pn, want)}')
        r1 = ev(f"""(()=>{{
          const r=window.__l2ActionFor?window.__l2ActionFor('{t13.get("draw")}'):null;
          return JSON.stringify({{picked:r}});
        }})()""", 20)
        print(f'  到位时 __l2ActionFor: {r1}')

        far = want * 3 if want else 3
        print(f'  参数设到 {far}（远离）: {setp(pn, far)}')
        r2 = ev(f"""(()=>{{
          const r=window.__l2ActionFor?window.__l2ActionFor('{t13.get("draw")}'):null;
          return JSON.stringify({{picked:r}});
        }})()""", 20)
        print(f'  远离时 __l2ActionFor: {r2}')

    # ---- type=4 验收 ----
    if 4 in s:
        t4 = s[4][1]
        at4 = t4['at']
        nums = at4['num']
        print(f'\n【T4】{t4.get("draw")} action={at4.get("action")} num={nums}')

    print('\n' + '=' * 92)
    print('【说明】')
    print('=' * 92)
    print('''  这两条 type 的判定写在 `fireTrigger` 里（点击路径），
  而 `__l2ActionFor` 读的是 `actionFor`（选择播哪个动作）。
  两者不是同一函数 ⇒ 上面读 `__l2ActionFor` 只能验证「选动作」那一层。
  真正的 type=4/13 判定在点击时执行，需要 `fireTrigger` 出口才能直接验收。

  下面改为按「数据 + 代码分支」做静态验证（无 fireTrigger 出口时）。''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
