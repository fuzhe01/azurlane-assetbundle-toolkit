#!/usr/bin/env python3
"""S579 验证假设：原实现是正确的，但探针读太早（put 只是入队，commit 在下一帧）。

## 判据
```
若 `__l2ListenerApplied` 在 play() 后**延迟 1~2 秒再读**有增量
⇒ 原实现正常 ⇒ 之前 N=0 是我读太早 ⇒ **删掉我新加的 _applyListenerChange**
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
MODEL = 'beilaosenlin_2'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11740
    pref = os.path.join(ROOT, '.diag', 's579_%d' % os.getpid())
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

    print('')
    print('=' * 88)
    print('S579 原实现：直接调后**延迟读**（put 是入队，commit 在下一帧）')
    print('=' * 88)

    v0 = ev("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex('dxbz4');"
            "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20)
    print('  调用前 dxbz4 =', v0)
    n0 = ev("(window.__l2ListenerApplied||0)", 20)
    print('  调用前 N =', n0)

    r = ev("(()=>{try{var f=window.__l2ListenerApply;"
           "var ret=f(1, {actionName:'touch_drag3', idle:0, draw:'', param:null});"
           "return String(ret);}catch(e){return 'ERR:'+e;}})()", 30)
    print('  立即返回 ret =', r)
    print('  立即 N =', ev("(window.__l2ListenerApplied||0)", 20), '（应已 +1）')

    print('\n  逐秒读参数（验证 commit 生效）:')
    for i in range(6):
        time.sleep(1.0)
        v = ev("(()=>{try{var c=window.__l2CoreRef();"
               "var pi=c.getParameterIndex('dxbz4');"
               "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20)
        n = ev("(window.__l2ListenerApplied||0)", 20)
        print('    t=%ds  v=%s  N=%s' % (i + 1, v, n))

    # 对照：走产品 play 入口
    print('\n  === 对照：走 __l2play 入口 ===')
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)
    print('  idle 后 v =', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex('dxbz4');"
           "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20))
    nA = ev("(window.__l2ListenerApplied||0)", 20)
    ev("(()=>{try{window.__l2play('touch_drag3');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)
    nB = ev("(window.__l2ListenerApplied||0)", 20)
    print('  play 前后 N: %s -> %s' % (nA, nB))
    print('  play 后 v =', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex('dxbz4');"
           "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())