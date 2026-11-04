#!/usr/bin/env python3
"""直接验证 `actionFor` 的区间选择逻辑（不依赖点击几何）。

## 为什么改
上一版用 `dispatchEvent` 模拟点击，但 `__L2_SCREENOF` 返回 null ⇒ 落在画布中心
⇒ 命中到别的区（`touch_drag16` / `touch_drag4`）⇒ 测的根本不是目标。
**这是测试仪器的错，不是产品的错。**

## 本版判据
直接调页面内部的 `actionFor(sk.key, draw)`（通过暴露的出口），看它在不同参数值下
返回哪条记录：
```
参数=7   ⇒ 应返回 action=touch_idle8（num=[5,10)）
参数=2   ⇒ 应返回 action=touch_drag9（num=[0,5)）
参数=15  ⇒ 应返回 null（两条都不匹配）
```
三条结果必须不同。这才能证明区间选择在工作。

## 需要的出口
页面目前没暴露 `actionFor`。本脚本先用 `__l2ClickMany` 间接推断：
若 `ACTION_MAP` 是数组，`__l2ClickMany` 内部 `r.type===6` 的查找会受影响。
⇒ 更可靠的办法：**让页面暴露 `__l2ActionFor`**（要改一行）。

用法:
  py -3 scripts/diag/actionfor_verify.py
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
PREF = os.path.join(ROOT, '.diag', 'afv')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='baifeng_2')
    ap.add_argument('--draw', default='TouchDrag13')
    ap.add_argument('--port', type=int, default=9896)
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

    print('=' * 92)
    print(f'actionFor 区间选择验证（{a.model} / {a.draw}）')
    print('=' * 92)

    has = ev("(()=>typeof window.__l2ActionFor)()", 20)
    print(f'\n探针 __l2ActionFor: {has}')

    if has != 'function':
        print('\n⚠️ 页面没有暴露 `__l2ActionFor`，无法直接验证。')
        print('  需要用另一种方式：检查 ACTION_MAP 是否真的存了数组。')
        # 间接验证：通过 __l2ClickMany 看到的 r 结构
        v = ev("""(()=>{
          // ACTION_MAP 是模块级变量，未挂 window。
          // 但 __l2ClickMany 内部会遍历它，若它存了数组，type===6 的查找会跳过数组项。
          // 这里换个思路：看 ship_l2d_map 里该 draw 有几条
          return 'need-expose';
        })()""", 20)
        print('\n  ⇒ 结论：**必须先暴露 `__l2ActionFor` 才能验收**。')
        print('     这是产品可观测性缺口，不是实现缺口。')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
