#!/usr/bin/env python3
"""验证 `build_param_drawables.py` 的 CDP 起页方式是否导致模型未加载。

## 脚本方式（`probe_with_cdp`）
```python
ver = urlopen(f'http://127.0.0.1:{CDP}/json/version')      # 连浏览器级 ws
tid = Target.createTarget(url='about:blank')                # 新建空白页
sid = Target.attachToTarget(tid, flatten=True)
Page.navigate({'url': f'{BASE}/gallery_v2/index.html?ship={mk}'})
time.sleep(12)
```
**与我直接 launch(url) 的差别**：
1. 它连的是**浏览器级** ws（`/json/version`），不是页面级
2. 它先建 `about:blank` 再 navigate

## 可疑点：`index.html?ship=xxx` 的 ship 参数依赖
页面读 `location.search` 决定加载哪个模型。若 `Page.navigate` 时
**URL query 里的 `ship` 被页面当作「上次会话的皮肤」覆盖**（localStorage 记忆），
就会加载**别的模型** —— 而模型确实加载了（350 键来自那个模型），
只是不是 `ougen_8`。

## 本脚本判据
用**与脚本完全相同的 CDP 流程**起页，然后读：
- 页面实际加载的模型参数名（前 4 个）
- `ShoseOff` 是否存在
- 与 `?ship=ougen_8` 应有的参数名（`Param494/Param500/...`）对比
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
PREF = os.path.join(ROOT, '.diag', 't2cdp')

import websocket


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10004)
    ap.add_argument('--sleep', type=float, default=12.0)
    a = ap.parse_args()

    import chrome_tree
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
                        '--window-size=1200,800', 'about:blank'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print('=' * 90)
    print(f'复现脚本的 CDP 起页方式（{a.model}，sleep={a.sleep}s）')
    print('=' * 90)

    # 等浏览器 ws 就绪
    ver = None
    for _ in range(60):
        try:
            ver = json.loads(urllib.request.urlopen(
                f'http://127.0.0.1:{a.port}/json/version', timeout=10).read().decode())
            break
        except Exception:
            time.sleep(0.5)
    if not ver:
        print('✗ 拿不到 /json/version')
        return 1
    print(f'\n  浏览器 ws: {ver.get("webSocketDebuggerUrl")}')

    ws = websocket.create_connection(ver['webSocketDebuggerUrl'], timeout=120, max_size=None)
    _id = [0]

    def raw(method, params=None, session=None, timeout=180):
        _id[0] += 1
        msg = {'id': _id[0], 'method': method, 'params': params or {}}
        if session:
            msg['sessionId'] = session
        ws.send(json.dumps(msg))
        t0 = time.time()
        while time.time() - t0 < timeout:
            m = json.loads(ws.recv())
            if m.get('id') == _id[0]:
                if 'error' in m:
                    return m['error']
                return m.get('result', {})
        return None

    tid = raw('Target.createTarget', {'url': 'about:blank'}).get('targetId')
    sid = raw('Target.attachToTarget', {'targetId': tid, 'flatten': True}).get('sessionId')
    raw('Runtime.enable', session=sid)
    raw('Page.enable', session=sid)
    print(f'  新建 target {tid[:12]}…，navigate 到 ?ship={a.model}')
    raw('Page.navigate', {'url': f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}'},
        session=sid)
    time.sleep(a.sleep)

    probe = """(()=>{
      try{
        const m=window.__l2ModelRef?window.__l2ModelRef():null;
        if(!(m&&m.internalModel&&m.internalModel.coreModel))
          return JSON.stringify({ready:false});
        const c=m.internalModel.coreModel;
        const ids=(c._model&&c._model.parameters&&c._model.parameters.ids)||[];
        return JSON.stringify({
          ready:true,
          drawableN: c.getDrawableCount? c.getDrawableCount():0,
          paramN: ids.length,
          hasShose: c.getParameterIndex('ShoseOff')>=0,
          first4: ids.slice(0,4),
          loc: location.search,
        });
      }catch(e){ return JSON.stringify({ready:false, err:''+e}); }
    })()"""
    r = raw('Runtime.evaluate', {'expression': probe, 'returnByValue': True}, session=sid)
    v = (r or {}).get('result', {}).get('value')
    print(f'\n  探测结果: {v}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    if not j.get('ready'):
        print('  ⇒ 页面未就绪 ⇒ sleep(12) 不够（但前面实测 5 秒就绪，需查本次差异）')
    elif not j.get('hasShose'):
        print(f'  ⇒ **hasShose=false，paramN={j.get("paramN")}，first4={j.get("first4")}**')
        print('     若 paramN != 582 ⇒ **加载的不是 ougen_8** ⇒ 这才是产物缺装扮参数的根因')
    else:
        print('  ⇒ 页面正常、hasShose=true ⇒ 本次复现**测得到**')

    raw('Target.closeTarget', {'targetId': tid})
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
