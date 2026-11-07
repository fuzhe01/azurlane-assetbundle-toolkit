#!/usr/bin/env python3
"""S565 对比 `__l2TruthFor`（同区域已存在的出口）与 `__l2ApplyListenerChange`（我加的）。

## 逻辑
```
两者都在 L2314 的 try 块内、同一闭包：
  L2653  try{ window.__l2TruthFor=... }catch(e){}
  L2708  const _applyListenerChange=...  ⇒ L2795 附近 try{ window.__l2ApplyListenerChange=... }catch(e){}
⇒ 若 __l2TruthFor 存在而 __l2ApplyListenerChange 不存在
   ⇒ 说明**我的导出语句没被执行**（可能在我插入的代码里有语法/引用错误，
     或者导出那行被插到了别的位置）
⇒ 若两者都不存在 ⇒ 整个 try 块没走到 ⇒ 是渲染时序问题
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11640
    pref = os.path.join(ROOT, '.diag', 's565_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=beilaosenlin_2'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=beilaosenlin_2', budget=200)
    print('[ready] %s %ss' % (ok, secs))
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 80)
    print('S565 出口存在性对比')
    print('=' * 80)
    probes = [
        '__l2TruthFor', '__l2ApplyListenerChange', '__l2ZoneStateFor',
        '__l2Rows', '__l2CoreRef', '__l2ModelRef', '__pinsOf',
        '__l2WriteDefaults', '__l2CostumeById',
    ]
    for nm in probes:
        r = ev("typeof window[%s]" % _j.dumps(nm), 25)
        print('  %-26s %s' % (nm, r))

    print('')
    print('  __l2TruthFor("touch_drag3") =>', ev(
        "(()=>{try{return JSON.stringify(window.__l2TruthFor('touch_drag3'));}"
        "catch(e){return 'ERR:'+e;}})()", 25))
    print('  __l2ChangeN:', ev("(window.__l2ChangeN||0)", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())