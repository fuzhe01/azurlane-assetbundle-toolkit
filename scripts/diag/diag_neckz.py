#!/usr/bin/env python3
"""S607 定位 aersasi_3 的 ParamNeckZ 为何 paramChanged=false。

## 现象
```
aersasi_3: headClick ok=False
  costume='ParamNeckZ'  costumeValBefore=?  costumeValAfter=?
  assert: costumeAsExpected=true, startIdle=true,
          paramChanged=**false**, cutToOtherEnd=**false**
⇒ 装扮热区命中、装扮优先路径走到，但**参数值没变**
```

## 待查
```
① costumeValBefore / costumeValAfter 的实际值
② __l2CostumeAreaOf('ParamNeckZ') 是否还有几何
③ click 时的 pin 状态（是否被 S543 白名单挡掉）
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
MODEL = 'aersasi_3'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11820
    pref = os.path.join(ROOT, '.diag', 's607_%d' % os.getpid())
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

    P_ = 'ParamNeckZ'
    print('')
    print('=' * 84)
    print('S607 %s / %s' % (MODEL, P_))
    print('=' * 84)

    R = ("(()=>{try{var c=window.__l2CoreRef();"
         "var pi=c.getParameterIndex(" + _j.dumps(P_) + ");"
         "var p=(window.__pinsOf&&window.__pinsOf())||(typeof __pinsOf==='function'?__pinsOf():{});"
         "return JSON.stringify({"
         "ix:pi," 
         "v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
         "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
         "mn:pi>=0?+c.getParameterMinimumValue(pi).toFixed(4):null,"
         "mx:pi>=0?+c.getParameterMaximumValue(pi).toFixed(4):null,"
         "inInitOv:(window.__l2InitOvParams)?window.__l2InitOvParams.has("
         + _j.dumps(P_) + "):'noexp',"
         "pin:(p&&p[" + _j.dumps(P_) + "]!==undefined)?+p[" + _j.dumps(P_) + "]:null});}"
         "catch(e){return 'ERR:'+e;}})()")

    print('\n[① 参数状态]')
    print('  ', ev(R, 25))
    print('\n[② 装扮区几何]')
    print('  ', ev("(()=>{try{var f=window.__l2CostumeAreaOf;"
           "if(typeof f!=='function') return 'no-export';"
           "var r=f(" + _j.dumps(P_) + ");"
           "return r? JSON.stringify({id:r.id,area:r.area,nVis:r.nVis}):'null';}"
           "catch(e){return 'ERR';}})()", 25))
    print('\n[③ 出口存在性]')
    for nm in ('__l2CostumeAreaOf', '__costumeToggle', '__l2CostumeById', '__pinsOf'):
        print('  %-22s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    print('\n[④ 直接 toggle，看值是否变化]')
    before = ev(R, 25)
    print('  toggle 前:', before)
    print('  toggle 调用:', ev(
        "(()=>{try{var f=window.__costumeToggle;"
        "return f? String(f(" + _j.dumps(P_) + ")) : 'no-fn';}catch(e){return 'ERR:'+e;}})()", 30))
    time.sleep(2.0)
    print('  toggle 后:', ev(R, 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())