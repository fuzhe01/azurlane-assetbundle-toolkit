#!/usr/bin/env python3
"""S658 改 S656 的判据：不依赖 `owner`（恒 null）也不依赖 `KEY2ROWS_CACHE[sk.key]`。

## 决定性（S657 实测）
```
`costumeHitV('TouchIdle1' 中心)` → {id:'Stock2', nVis:9, _fromMarker:false, **owner:null**}
`__l2ActionFor('TouchIdle1')`    → {action:'touch_idle1', type:2, ...}   ✅
⇒ S656 判据链：
   ① _am656 拿到 action ✅
   ② cb.owner === null ⇒ 跳过"同区"短路
   ③ KEY2ROWS_CACHE[sk.key] 为空（sk.key 取不到）⇒ 循环 0 次 ⇒ 未命中"同区"
   ④ return true ⇒ **cb=null 应当生效**
⇒ 但实测仍不播 ⇒ 要么判据没被执行，要么 cb=null 后仍有别的分支拦
```

## 换一条**不依赖 sk.key** 的判据
```
用产品自己的出口 `__l2CostumeById(id)` / `__l2CostumeAreaOf(key)` 得到该 cb 的**触发区名**：
  cb.id → 该装扮参数对应的 draw（真源 parameter→draw_able_name）
⇒ 若 draw ≠ 本区 ⇒ 跨区 ⇒ 动作优先
⇒ 这条不依赖 sk.key（出口内部自己处理）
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
MODEL = 'ougen_8'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 12240
    prof = os.path.join(ROOT, '.diag', 's658_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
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
        CT.kill_tree(proc.pid, profile=prof)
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
                    return 'EXC:' + str(d.get('description') or '')[:160]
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
    print('=' * 92)
    print('S658 用产品出口查 cb.id 的归属 draw（不依赖 sk.key）')
    print('=' * 92)
    for pid in ('Stock2', 'Stock1', 'Cloth2', 'Param26', 'ShoseOff'):
        r = ev("(()=>{try{var f=window.__l2CostumeAreaOf;"
               "if(typeof f!=='function') return 'no-export';"
               "var x=f(%s);"
               "return x? JSON.stringify({id:x.id, area:x.area, nVis:x.nVis}) : 'null';}"
               "catch(e){return 'ERR:'+e.message;}})()" % _j.dumps(pid), 25)
        print('   %-12s __l2CostumeAreaOf → %s' % (pid, str(r)[:78]))

    print('')
    print('[__l2CostumeById 是否给出 draw/trigger]')
    for pid in ('Stock2', 'Stock1', 'Cloth2'):
        r = ev("(()=>{try{var f=window.__l2CostumeById;"
               "if(typeof f!=='function') return 'no-export';"
               "var x=f(%s);"
               "return x? JSON.stringify({keys:Object.keys(x), "
               "id:x.id, draw:x.draw, trigger:x.trigger, label:x.label}) : 'null';}"
               "catch(e){return 'ERR:'+e.message;}})()" % _j.dumps(pid), 25)
        print('   %-12s → %s' % (pid, str(r)[:110]))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())