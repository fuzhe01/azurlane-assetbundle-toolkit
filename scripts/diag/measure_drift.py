#!/usr/bin/env python3
"""S609 量测 ParamNeckZ 在**无操作**时的自漂移（这是 headClick 判据失效的可能根因）。

## 决定性线索（S608 实测）
```
试验 A：点击因语法错**没发出去**，但 v 从 5.2255 → 10.6917（+5.47）
试验 B：同上，v 从 0.1926 → 1.1654（+0.97）
⇒ 参数在**无任何点击**的情况下自行漂移
⇒ 若漂移幅度 > 判据阈值 0.5 ⇒ `paramChanged` 会被漂移"伪装成已变化"
   ⇒ 反之也会把真变化淹没
```

## 量测
```
① 静置 10s，每 0.5s 读一次，看漂移幅度与周期
② 记录 pin / cur（是否待机组 / 是否有 pin）
③ 判断是 curve / physics / 还是 pin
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
MODEL = 'aersasi_3'
P_ = 'ParamNeckZ'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11860
    pref = os.path.join(ROOT, '.diag', 's609_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    R = ("(()=>{try{var c=window.__l2CoreRef();"
         "var i=c.getParameterIndex(" + _j.dumps(P_) + ");"
         "var m=window.__l2ModelRef();"
         "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
         "var st=(mgr&&mgr.state)||{};"
         "return JSON.stringify({"
         "v:i>=0?+c.getParameterValueByIndex(i).toFixed(4):null,"
         "g:String(st.currentGroup||'')});}catch(e){return 'ERR';}})()")

    print('')
    print('=' * 84)
    print('S609 %s/%s 无操作自漂移（20 采样 × 0.5s）' % (MODEL, P_))
    print('=' * 84)
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)
    vals = []
    for k in range(20):
        r = ev(R, 20)
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        vals.append((d.get('v'), d.get('g')))
        time.sleep(0.5)
    vs = [x[0] for x in vals if x[0] is not None]
    print('  轨迹: %s' % vs)
    if vs:
        print('  min=%.4f max=%.4f 幅度=%.4f' % (min(vs), max(vs), max(vs) - min(vs)))
        print('  ⇒ 判据阈值 0.5 ⇒ **漂移 %s 阈值**'
              % ('超过' if (max(vs) - min(vs)) > 0.5 else '未超过'))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())