#!/usr/bin/env python3
"""S558 定点验证：同一行里 `+d` 触发组 PASS、`-d` 触发组 FAIL 是否真产品缺陷。

## 现象（summarize_eval_fullkey.py 完整键明细）
```
anninvwang_2 / row 960012124 / touch_drag8   range=[0,3] range_abs=1 start=0
  touch_idle1 -> +3 : after=3.0  PASS ✅
  touch_idle3 -> +3 : after=3.0  PASS ✅
  touch_idle8 -> -3 : after=0.0  FAIL ❌
  touch_idle9 -> +3 : after=3.0  PASS ✅
⇒ 同行的 +d 都 PASS，只有 -d 的触发组 FAIL

beilaosenlin_2 / row 80601131 / dxbz4  range=[0,1] range_abs=1 start=0
  touch_drag3  -> +1 : after=1.0  PASS ✅
  touch_idle18 -> -1 : after=0.0  FAIL ❌
```

## 两种可能（必须分开）
```
A. 产品缺陷：对 -d 触发的脚本路径不写参
B. 我的期望算错：range_abs 下 abs(0 + (-3)) = 3，
   但真源的 fixParameterTargetValue 有**方向归零**（L908-912，drag_direct）
   ⇒ 若 drag_direct != 0 ⇒ 负值会被归 0 ⇒ **期望应是 0**
   ⇒ 而这两行 drag_direct = 0 ⇒ 不归零 ⇒ 期望仍是 3
⇒ 需实测产品在 touch_idle8 / touch_idle18 时到底写了什么
```

## 本脚本：逐触发组播一次，读参数与 pin 状态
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

CASES = [
    ('anninvwang_2', 'touch_drag8', [('touch_idle1', 3), ('touch_idle8', 3),
                                     ('touch_idle9', 3)]) ,
    ('beilaosenlin_2', 'dxbz4', [('touch_drag3', 1), ('touch_idle18', 1)]),
]


def one(model, param, groups, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    pref = os.path.join(ROOT, '.diag', 's558_%d_%d' % (int(time.time()), os.getpid()))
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
                    return 'EXC:' + str(d.get('description') or '')[:140]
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

    READ = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + _j.dumps(param) + ");"
            "var m=window.__l2ModelRef();"
            "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
            "var st=(mgr&&mgr.state)||{};"
            "var p=(window.__pinsOf&&window.__pinsOf())||{};"
            "return JSON.stringify({"
            "v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "pin:(p[" + _j.dumps(param) + "]!==undefined)?+p[" + _j.dumps(param) + "]:null,"
            "g:String(st.currentGroup||'')});}catch(e){return 'ERR:'+e;}})()")

    def snap():
        r = ev(READ, 25)
        try:
            return _j.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    out = {'model': model, 'param': param, 'steps': []}
    for g, want in groups:
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
        time.sleep(1.5)
        s0 = snap()
        ev("(()=>{try{window.__l2play(" + _j.dumps(g) + ");}catch(e){}return 1;})()", 25)
        # 播起后立刻看 pin，再等回落
        t0 = time.time()
        g_seen = None
        while time.time() - t0 < 2.0:
            s = snap()
            if s.get('g') == g:
                g_seen = s
                break
            time.sleep(0.15)
        s_mid = snap()
        # 等回落待机
        for _ in range(60):
            time.sleep(0.3)
            s = snap()
            if s.get('g') in ('idle', 'idle1', 'idle2', 'idle3'):
                break
        s_after = snap()
        out['steps'].append({
            'group': g, 'want_eff': want,
            'before': s0, 'started': g_seen, 'mid': s_mid, 'after': s_after})

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    return out


def main():
    print('=' * 90)
    print('S558 逐触发组定点：+d 组 PASS 而 -d 组 FAIL 的真实原因')
    print('=' * 90)
    for i, (model, param, groups) in enumerate(CASES):
        r = one(model, param, groups, 11580 + i * 2)
        if 'err' in r:
            print('  ❌ %s %s' % (model, r['err']))
            continue
        print('\n--- %s / %s ---' % (model, param))
        for st in r['steps']:
            print('  触发组 %-14s 期望=%s' % (st['group'], st['want_eff']))
            for tag in ('before', 'started', 'mid', 'after'):
                d = st.get(tag) or {}
                print('    %-8s v=%-8s pin=%-6s g=%s'
                      % (tag, d.get('v'), d.get('pin'), d.get('g')))
    print('')
    print('=' * 90)
    print('判读：若 -d 组的 pin 有值但 v 没变 ⇒ 产品写了 pin 但曲线没让路')
    print('      若 -d 组的 pin 为 None 且 v 不变 ⇒ 产品根本没写（真缺陷）')
    print('=' * 90)
    return 0


if __name__ == '__main__':
    sys.exit(main())