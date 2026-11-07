#!/usr/bin/env python3
"""S574 验证**原实现** `_listenerApplyFor` 是否活着（用 `__l2ListenerApplied`）。

## 审核裁决的判据
```
播一次动作后读 `__l2ListenerApplied`：
  +1  ⇒ 原实现活着 ⇒ 17 条 PASS 是真通过 ⇒ **删掉我新加的 _applyListenerChange**
  不变 ⇒ 原实现有缺陷 ⇒ 才需要保留我的实现（但必须补通道 2/3）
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

CASES = [('beilaosenlin_2', 'dxbz4',
          [('touch_drag3', 1), ('touch_idle18', 1)])]


def run(model, param, groups, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    pref = os.path.join(ROOT, '.diag', 's574_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + model],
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
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'CDP'}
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=200)
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    out = {'model': model, 'param': param, 'steps': [],
           'hasOrigin': ev("typeof window.__l2ListenerApply", 20),
           'hasMine': ev("typeof window.__l2ApplyListenerChange", 20),
           'execRef': ev("typeof window.__l2ParamExecRef", 20)}

    RD = ("(()=>{try{var c=window.__l2CoreRef();"
          "var pi=c.getParameterIndex(" + _j.dumps(param) + ");"
          "return JSON.stringify({v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null});}"
          "catch(e){return 'ERR';}})()")

    def vnow():
        r = ev(RD, 25)
        try:
            return json.loads(r).get('v') if isinstance(r, str) else None
        except Exception:
            return None

    for g, want in groups:
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
        time.sleep(1.5)
        v0 = vnow()
        n0 = ev("(window.__l2ListenerApplied||0)", 20)
        m0 = ev("(window.__l2ChangeN||0)", 20)
        ev("(()=>{try{window.__l2play(" + _j.dumps(g) + ");}catch(e){}return 1;})()", 25)
        time.sleep(1.8)
        n1 = ev("(window.__l2ListenerApplied||0)", 20)
        m1 = ev("(window.__l2ChangeN||0)", 20)
        for _ in range(50):
            time.sleep(0.3)
            cg = ev("(()=>{try{return String((window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'');}catch(e){return '';}})()", 20)
            if cg in ('idle', 'idle1', 'idle2', 'idle3'):
                break
        v1 = vnow()
        out['steps'].append({'g': g, 'want': want, 'v0': v0, 'v1': v1,
                             'originN': (n0, n1), 'mineN': (m0, m1)})

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    return out


def main():
    print('=' * 88)
    print('S574 原实现 _listenerApplyFor 是否活着（__l2ListenerApplied 计数）')
    print('=' * 88)
    for i, (model, param, groups) in enumerate(CASES):
        r = run(model, param, groups, 11680 + i * 2)
        if 'err' in r:
            print('  ❌ %s %s' % (model, r['err']))
            continue
        print('\n--- %s / %s ---' % (model, param))
        print('  出口: __l2ListenerApply=%s  __l2ApplyListenerChange=%s  量 __l2ParamExecRef=%s'
              % (r['hasOrigin'], r['hasMine'], r['execRef']))
        for st in r['steps']:
            print('  组 %-14s v: %s -> %s' % (st['g'], st['v0'], st['v1']))
            print('       原实现 N: %s -> %s   我的 N: %s -> %s'
                  % (st['originN'][0], st['originN'][1],
                     st['mineN'][0], st['mineN'][1]))
    print('')
    print('=' * 88)
    print('判读：原实现 N 有增量 ⇒ 它活着 ⇒ **删掉我新加的**（避免双写）')
    print('      原实现 N 无增量、我的有 ⇒ 原实现有缺陷 ⇒ 保留我的但补通道 2/3')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())