#!/usr/bin/env python3
"""定位 `build_param_drawables.py` 为何对 `ougen_8` 探测失败。

## 已确认的关键事实
```
产品运行时 ShoseOff 驱动 9 件（完全可以被探测到）   ✅
产物 param_drawables['ougen_8'] 里 ShoseOff 不在     ❌
costume_params['ougen_8'] 有 13 项                   ✅
param_drawables['ougen_8'] 有 350 键（无装扮项）      ← 异常
```

## 脚本侧的可疑点
`scripts/build_param_drawables.py:147-148`：
```python
raw('Page.navigate', {'url': f'{BASE}/gallery_v2/index.html?ship={mk}'}, sid)
time.sleep(12)
```
**固定 12 秒、无就绪校验。** `ougen_8` 的 moc3 有 4.7MB、47 个 motion，
加载时间可能超过 12 秒 ⇒ 此时 `window.__l2ModelRef()` 可能还不存在或指向未就绪的模型
⇒ PROBE_JS 里的 `c.getParameterIndex(pid)` 全部返回 -1 或者探测到的是**别的模型**。

**但更可能的是**：`PROBE_JS` 里 `window.__probeParams` 是**先设**的，
而 `__l2ModelRef` 若未就绪，`PROBE_JS` 第一行就抛错 ⇒ 整个 promise reject
⇒ 返回 `v=undefined` ⇒ `result[mk]` 不赋值 ⇒ **但产物里 ougen_8 有 350 键**…

⇒ 说明探测**成功了**，只是装扮参数被 `if(ix<0) continue` 跳过。
   ⇒ **`ix<0` ⇒ 页面加载的不是 `ougen_8`**，而是某个默认模型。

## 本脚本目的
复现「12 秒后页面是否就绪」，并给出**就绪判据**（而非固定 sleep）。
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
PREF = os.path.join(ROOT, '.diag', 't2ready')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10000)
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

    t0 = time.time()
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
                    return None
                return r.get('result', {}).get('value')
        return None

    print('=' * 90)
    print(f'就绪时间测量（{a.model}）：验证 12 秒是否够')
    print('=' * 90)
    print(f'  启动时刻 t0')

    probe = """(()=>{
      try{
        const m=window.__l2ModelRef?window.__l2ModelRef():null;
        if(!(m&&m.internalModel&&m.internalModel.coreModel))
          return JSON.stringify({ready:false, why:'no model'});
        const c=m.internalModel.coreModel;
        const n=c.getDrawableCount? c.getDrawableCount():0;
        const ids=(c._model&&c._model.parameters&&c._model.parameters.ids)||[];
        const hasShose = c.getParameterIndex('ShoseOff')>=0;
        return JSON.stringify({ready:n>0, drawableN:n, paramN:ids.length, hasShose,
          firstParams: ids.slice(0,4)});
      }catch(e){ return JSON.stringify({ready:false, err:''+e}); }
    })()"""

    for i in range(24):
        time.sleep(1)
        v = ev(probe, 15)
        el = time.time() - t0
        print(f'  [{el:5.1f}s] {v}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 若 `hasShose=false` 直到很晚 ⇒ 12 秒不足以就绪 ⇒ build_param_drawables 的 sleep(12) 是根因
  · 若 `firstParams` 不是 ougen_8 的参数名 ⇒ 页面加载了别的模型
  · 正确做法：**轮询到 hasShose=true**（或 drawableN>0 且参数表含目标名），而不是固定 sleep''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
