#!/usr/bin/env python3
"""S534 查 `_initOvParams` 与 `_writeDefaults` 的 pid 是否同名。

## 现状（S533 修完 TDZ 后）
```
mingji_2/ParamBox : before v=1 ✅（初始化生效了）   after v=0 ❌（播动作被抹）
gaoxiong_7        : before v=2                    after v=1
wuqi_3            : before v=180                  after v=-180
⇒ **初始化现在生效了**，但播动作后仍被 `_writeDefaults` 对齐默认值抹掉
⇒ 说明 `!_initOvParams.has(_pid531)` 这个条件**没有拦住**
```

## 两种可能
```
A. `_initOvParams` 存的是 `_pid`（来自 `window.__l2Rows()` 的 `parameter` 字段，
   可能是 `TouchDrag7` 之类的 draw 名或 `touch_drag7`）
   而 `_pid531` 来自 `core2._parameterIds[i]`（实测是 `touch_drag7`）
   ⇒ **若两者不同 ⇒ has() 恒 false ⇒ 条件失效**

B. `_initOvParams` 是空的（add 从未成功）
```

## 本脚本读三样东西
```
① `__l2InitOvParams` 的内容（Set → 转数组）
② 该模型的 `__l2Rows()` 里对应行的 `parameter` / `param` / `action` 字段
③ `core._parameterIds` 里 ix=57 / 10 / 12 的原始值
⇒ 三者对照，就能定是命名不一致还是集合为空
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

CASES = [('mingji_2', 'ParamBox'), ('gaoxiong_7', 'Touch_drag9'),
         ('wuqi_3', 'touch_drag7')]


def one(model, param, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait

    pref = os.path.join(ROOT, '.diag', 's534_%d_%d' % (int(time.time()), os.getpid()))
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
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=200)
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(4.5)

    out = {'model': model, 'param': param}
    out['initOvParams'] = ev("(()=>{try{var S=window.__l2InitOvParams;"
                             "if(!S) return 'no-export';"
                             "return JSON.stringify(Array.from(S));}catch(e){return 'ERR';}})()", 25)
    out['initN'] = ev("(()=>{return (window.__l2InitOverrideN||0);})()", 20)
    out['rows'] = ev("(()=>{try{var rs=(typeof window.__l2Rows==='function')"
                     "? window.__l2Rows() : null;"
                     "if(!rs) return 'no-rows';"
                     "var hits=rs.filter(function(r){"
                     "return String(r.parameter||r.param||r.action||'')==="
                     + json.dumps(param) + ";"
                     "});return JSON.stringify(hits.slice(0,3));}catch(e){return 'ERR';}})()", 25)
    out['ids'] = ev("(()=>{try{var c=window.__l2CoreRef();"
                    "var ids=c._parameterIds;"
                    "var pi=c.getParameterIndex(" + json.dumps(param) + ");"
                    "return JSON.stringify({ix:pi, raw:(ids&&pi>=0)?String(ids[pi]):null});}"
                    "catch(e){return 'ERR';}})()", 25)
    out['wdvErr'] = ev("(()=>{return (window.__l2WdvErr||'none');})()", 20)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.2)
    return out


def main():
    print('=' * 86)
    print('S534 命名一致性对照（_initOvParams 存什么 vs _writeDefaults 用什么）')
    print('=' * 86)
    for i, (model, param) in enumerate(CASES):
        r = one(model, param, 11495 + i * 2)
        print('\n--- %s / %s ---' % (model, param))
        for k in ('initN', 'initOvParams', 'ids', 'rows', 'wdvErr'):
            v = r.get(k)
            print('  %-14s %s' % (k, str(v)[:170] if v is not None else 'None'))

    print('')
    print('=' * 86)
    print('判读：若 initOvParams 里的名字 != ids.raw ⇒ **命名不一致 ⇒ has() 恒 false**')
    print('=' * 86)
    return 0


if __name__ == '__main__':
    sys.exit(main())