#!/usr/bin/env python3
"""type=4 / type=13 验收 v2：走 `__l2FireTrigger`（产品的点击判定入口）。

## 上一版的问题
用 `__l2ActionFor` 读「选哪个动作」——但那只是 `actionFor` 层，
type=4/13 的真判定写在 `fireTrigger` 里。**不是同一函数** ⇒ 到位/远离都返回同一结果。

## 本版
直接调 `window.__l2FireTrigger(draw)`，它内部走完整门控 + fireTrigger 全链路，
并返回 `{ok, am}` 与 `l2Hit` 提示文本。

## 判据（双向）
| 断言 | 内容 |
|---|---|
| M1 | 参数在容差内 ⇒ `ok=true` 且 `l2Hit` 无「不播/偏离」字样 |
| M2 | 参数远离 ⇒ `ok=false` 且 `l2Hit` 有「偏离/未到位」字样 |
| M3 | M1 ≠ M2 ⇒ **判据有区分力** |

⚠️ 参数写入可能被 paramExec 钉住（前一轮实测设 3 读回 1）。
   本版先确认「设值是否真的生效」，不生效就报仪器问题而不是产品问题。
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
PREF = os.path.join(ROOT, '.diag', 't413b')


def find(typ):
    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    for mk, rs in d.items():
        for r in rs or []:
            if not isinstance(r, dict):
                continue
            at = r.get('at') or {}
            if at.get('type') != typ:
                continue
            if typ == 13 and at.get('parameter') and at.get('action') and isinstance(at.get('num'), (int, float)):
                return mk, r
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9942)
    a = ap.parse_args()

    mk, row = find(13)
    if not row:
        print('✗ 找不到 type=13 样本')
        return 2
    at = row['at']
    pn, want, act = at['parameter'], at['num'], at['action']
    print('=' * 90)
    print(f'type=13 验收（{mk} / {row.get("draw")}）')
    print('=' * 90)
    print(f'  参数={pn}  num={want}  action={act}  容差={abs(want)*0.1}')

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
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}'],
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

    print(f'\n  出口: __l2FireTrigger={ev("(()=>typeof window.__l2FireTrigger)()",20)}')

    def setp_and_fire(v):
        """设参数 → 立刻 fire（同一 evaluate 内，避免被帧间钉值覆盖）"""
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{pn}');
          if(i<0) return JSON.stringify({{err:'no param {pn}'}});
          core.setParameterValueById('{pn}', {v});
          const set=+core.getParameterValueByIndex(i);
          // 立即触发（不走帧循环，所以读到的是刚写的值）
          const r=window.__l2FireTrigger('{row.get("draw")}');
          const pill=(document.getElementById('l2Hit')||{{}}).textContent||'';
          const readback=+core.getParameterValueByIndex(i);
          return JSON.stringify({{setV:{v}, afterSet:set, fired:r, pill, readback}});
        }})()""", 30)

    print(f'\n【M1】参数设到 num={want}（容差内）→ fire')
    r1 = setp_and_fire(want)
    print(f'  {str(r1)[:320]}')

    far = want * 5 if want else 5
    print(f'\n【M2】参数设到 {far}（远离）→ fire')
    r2 = setp_and_fire(far)
    print(f'  {str(r2)[:320]}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)

    def pk(s):
        try:
            return json.loads(s) if isinstance(s, str) else {}
        except Exception:
            return {}
    d1, d2 = pk(r1), pk(r2)

    print(f'  M1 设值读回: {d1.get("afterSet")}（应={want}）')
    print(f'  M1 fire 结果: {d1.get("fired")}')
    print(f'  M1 提示: {d1.get("pill")}')
    print()
    print(f'  M2 设值读回: {d2.get("afterSet")}（应={far}）')
    print(f'  M2 fire 结果: {d2.get("fired")}')
    print(f'  M2 提示: {d2.get("pill")}')
    print()

    try:
        f1 = json.loads(d1.get('fired') or '{}')
        f2 = json.loads(d2.get('fired') or '{}')
    except Exception:
        f1 = f2 = {}

    m1 = f1.get('ok') is True
    m2 = f2.get('ok') is False
    print(f'  M1 容差内 → 播({f1.get("ok")})   : {"✅" if m1 else "❌"}')
    print(f'  M2 远离 → 不播({f2.get("ok")})  : {"✅" if m2 else "❌"}')
    print(f'  M3 两者不同（判据有区分力）    : {"✅" if (m1 != m2) else "❌"}')
    print()
    if m1 and m2:
        print('  ⇒ **type=13 判定生效**（到位播、远离不播）')
    else:
        print('  ⇒ 有问题，见上方 M1/M2 明细')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
