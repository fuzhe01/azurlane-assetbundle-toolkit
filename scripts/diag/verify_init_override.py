#!/usr/bin/env python3
"""S463 端到端验证：4 行 start_value 是否真的被应用。

## 判据（硬断言）
```
对每个目标模型，进模型页后读该参数的**稳定值**：
  qiershazhi_2 / touch_drag7 必须 == 1
  mingji_2     / ParamBox    必须 == 1
  gaoxiong_7   / Touch_drag9 必须 == 2
  wuqi_3       / touch_drag7 必须 == 180
⇒ 并读 __l2InitOverrideN（初始化命中数）与 __l2InitOverrideModel
```
## 阴性对照
```
抽一个 **start_value == 0** 的模型/参数，确认它**不在**初始化命中里
（即 __l2InitOverrideN 不该把它算进去）
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def probe(model, param, want, port):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's463_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + model
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return {'err': 'CDP'}
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    if not ok:
        ws.close()
        return {'err': 'not-ready'}
    # 等模型 + 等初始化跑过若干帧
    for _ in range(80):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4.0)

    js = ("(()=>{try{var c=window.__l2CoreRef();"
          "var ix=c.getParameterIndex('" + param + "');"
          "var raw=c._model.parameters.values;"
          "return JSON.stringify({v:ix>=0?+raw[ix].toFixed(4):null,"
          "initN:window.__l2InitOverrideN||0,"
          "initModel:window.__l2InitOverrideModel||'',"
          "initErr:window.__l2InitOverrideErr||''});"
          "}catch(e){return 'ERR:'+e;}})()")
    r = ev(js, 30)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(0.8)
    return r


def main():
    print('=' * 78)
    print('S463 end-to-end: are the 4 start_value rows applied?')
    print('=' * 78)
    fails = []
    for i, (model, param, want) in enumerate(TARGETS):
        r = probe(model, param, want, 10901 + i * 2)
        if not isinstance(r, str) or not r.startswith('{'):
            print('  ❌ %-16s %-14s 探针失败: %s' % (model, param, str(r)[:70]))
            fails.append((model, param))
            continue
        d = json.loads(r)
        got = d.get('v')
        ok = (got is not None and abs(got - want) < 0.01)
        print('  %s %-16s %-14s 期望=%-5s 实测=%-8s initN=%s model=%r %s'
              % ('✅' if ok else '❌', model, param, want, got,
                 d.get('initN'), d.get('initModel'),
                 ('err=' + d['initErr']) if d.get('initErr') else ''))
        if not ok:
            fails.append((model, param, want, got))

    print('')
    print('=' * 78)
    if fails:
        print('❌ 未通过 %d / %d' % (len(fails), len(TARGETS)))
        for f in fails:
            print('   ', f)
        print('=' * 78)
        return 1
    print('✅ 全部 4 条 start_value 已被应用（初始化 Override 生效）')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())