#!/usr/bin/env python3
"""S580 判定：play('touch_drag3') 后 v=1 到底是谁写的（我的实现 or 原实现 or 曲线）。

## 判据（三条计数/出口全部读）
```
__l2ChangeN        = 我的 _applyListenerChange 累计
__l2ListenerApplied= 原 _listenerApplyFor 累计
__l2ExecDump / snap= paramExec 的入队快照（能看出是否经 paramExec）
⇒ 若 __l2ChangeN 涨 ⇒ 我写的
⇒ 若 __l2ListenerApplied 涨 ⇒ 原实现写的
⇒ 两者都不涨但 v 变了 ⇒ 是**曲线**写的（假象，不是 change）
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

    port = 11760
    pref = os.path.join(ROOT, '.diag', 's580_%d' % os.getpid())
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

    V = ("(()=>{try{var c=window.__l2CoreRef();"
         "var pi=c.getParameterIndex('dxbz4');"
         "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()")

    def state(tag):
        v = ev(V, 20)
        mn = ev("(window.__l2ChangeN||0)", 20)
        on = ev("(window.__l2ListenerApplied||0)", 20)
        dg = ev("(()=>{try{return JSON.stringify(window.__l2ChangeDbg||null);}catch(e){return 'ERR';}})()", 25)
        print('  %-16s v=%-8s 我的N=%-4s 原N=%-4s dbg=%s'
              % (tag, v, mn, on, str(dg)[:80]))
        return v, mn, on

    print('')
    print('=' * 88)
    print('S580 谁在写 dxbz4')
    print('=' * 88)

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)
    state('idle 后')

    print('\n  播 touch_drag3：')
    ev("(()=>{try{window.__l2play('touch_drag3');}catch(e){}return 1;})()", 25)
    for i in range(5):
        time.sleep(0.6)
        state('  t=%.1fs' % (0.6 * (i + 1)))

    print('\n  ⇒ 判读：')
    print('     我的N 涨 ⇒ 我写的（应与原实现二选一）')
    print('     原N   涨 ⇒ 原实现写的（应删掉我的）')
    print('     两者不涨但 v 变 ⇒ **曲线**写的（change 从未执行）')

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())