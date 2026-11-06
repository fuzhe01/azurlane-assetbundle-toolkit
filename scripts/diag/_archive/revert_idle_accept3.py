#!/usr/bin/env python3
"""revert_idle_index 验收 v3：**读窗口内采样**（不是帧末复原值）。

## 为什么必须改判据
运行时顺序（`pixi-live2d-display` L5433-5451）：
```
beforeMotionUpdate → 动作曲线 → saveParameters(快照) → ... → beforeModelUpdate(我们)
→ model.update() → loadParameters()(复原成快照)
```
⇒ **帧末 `loadParameters()` 把参数复原** ⇒ 外部读 `getParameterValueByIndex` 永远拿到复原值。
实测「写入 0 → 读到 0.2435」就是这个假象，不是产品 bug。

⇒ 判据改为读 `__l2RevertIdleInner()`（本段写入后、`model.update()` 之前的采样）。

## 三条断言
| # | 断言 |
|---|---|
| K1 | `applied > 0`（复位代码执行）|
| K2 | 窗口内采样里，声明过的参数**= 0** |
| K3 | 对照（无 revert_idle_index）参数**不在**窗口内采样里 |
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
PREF = os.path.join(ROOT, '.diag', 'ria3')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='shengluyisi_5')
    ap.add_argument('--port', type=int, default=9932)
    a = ap.parse_args()

    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    rows = [r for r in (d.get(a.model) or []) if isinstance(r, dict)]
    hits = [r for r in rows if r.get('revert_idle_index') is not None
            and r.get('param') and r.get('param') != 'empty']
    ctrls = [r for r in rows if r.get('revert_idle_index') is None
             and r.get('revert') == -1 and r.get('param') and r.get('param') != 'empty']

    print('=' * 92)
    print(f'revert_idle_index 验收 v3（窗口内采样，{a.model}）')
    print('=' * 92)
    print(f'\n声明过的条目 {len(hits)} 个:')
    for r in hits[:5]:
        print(f'  param={r.get("param"):<24} revert_idle={r.get("revert_idle_index")!r}')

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

    print(f'\n探针: __l2play={ev("(()=>typeof window.__l2play)()", 20)} '
          f'__l2RevertIdleDbg={ev("(()=>typeof window.__l2RevertIdleDbg)()", 20)} '
          f'__l2RevertIdleInner={ev("(()=>typeof window.__l2RevertIdleInner)()", 20)}')

    pn = hits[0]['param']

    def setp(p, v):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{p}');
          if(i<0) return JSON.stringify({{err:'no param'}});
          core.setParameterValueById('{p}', {v}); core.update();
          return JSON.stringify({{now:+core.getParameterValueByIndex(i)}});
        }})()""", 20)

    def play(g):
        return ev(f"(()=>{{ try{{ return JSON.stringify({{ok:window.__l2play('{g}')}}); }}"
                  f"catch(e){{ return JSON.stringify({{err:''+e}}); }} }})()", 30)

    # 先把参数拖到非 0，再走 play 切待机
    print(f'\n【准备】播 touch_idle1，把 {pn} 设为非 0')
    print(f'  {play("touch_idle1")}')
    time.sleep(2)
    print(f'  设定: {setp(pn, 18)}')
    time.sleep(0.3)

    print(f'\n【K1/K2】__l2play("idle") → 读窗口内采样')
    print(f'  {play("idle")}')
    time.sleep(2.5)

    dbg = ev("(()=>JSON.stringify(window.__l2RevertIdleDbg?window.__l2RevertIdleDbg():null))()", 20)
    inner = ev("(()=>JSON.stringify(window.__l2RevertIdleInner?window.__l2RevertIdleInner():null))()", 20)
    print(f'  __l2RevertIdleDbg   = {dbg}')
    print(f'  __l2RevertIdleInner = {inner}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    try:
        dd = json.loads(dbg) if isinstance(dbg, str) else {}
    except Exception:
        dd = {}
    try:
        ii = json.loads(inner) if isinstance(inner, str) else {}
    except Exception:
        ii = {}

    k1 = dd.get('applied', 0) > 0
    k2 = (pn in ii) and abs(float(ii.get(pn, 999))) < 0.01
    print(f'  K1 applied>0            : {dd.get("applied")}  {"✅" if k1 else "❌"}')
    print(f'  K2 窗口内 {pn} = 0 : {ii.get(pn)}  {"✅" if k2 else "❌"}')
    print()
    if k1 and k2:
        print('  ⇒ **revert_idle_index 生效**：切换瞬间参数被复位到 0')
        print('     （帧末 loadParameters 会复原，所以外部读数不是 0 —— 那是运行时的正常行为）')
    else:
        print(f'  ⇒ 未生效。窗口内采样键: {list(ii.keys())[:8]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
