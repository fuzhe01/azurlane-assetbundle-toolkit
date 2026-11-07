#!/usr/bin/env python3
"""S592 精确量测：`ButtHeart1` 的 pin 与 v 的时序关系。

## 必须回答的问题
```
WF-16 第 9 步：touch_idle11 后 max opacity=**0**（修复前是 1）
  ⇒ 参数 3.8167 但像素不动 ⇒ 这 8 个 drawable 的 opacity 由什么决定？
WF-16 第 15 步：pin=12 恒定，v 在 0.2~0.4（渐显）
  ⇒ pin 钉住 12 ⇒ 心形被固定 = 老缺陷复发
```

## 量测项
```
① touch_idle11 播放期间，ButtHeart1 的 pin / v / 8 个 drawable 的 opacity
② 对比修复前（wf16_v12 vs wf16_v10 的数字）
③ 确认 pin=12 是谁写的（state_sets? change? 曲线?）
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
PARAM = 'ButtHeart1'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11800
    pref = os.path.join(ROOT, '.diag', 's592_%d' % os.getpid())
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
         "var pi=c.getParameterIndex(" + _j.dumps(PARAM) + ");"
         "var p=(window.__pinsOf&&window.__pinsOf())||{};"
         "var sp=c._savedParameters;"
         "var ids=[639,640,641,642,652,653,820,821];"
         "var op=ids.map(function(d){try{var m=window.__l2ModelRef();"
         "var dr=m.internalModel.coreModel._model.drawables;"
         "return (dr&&dr[d])?(+dr[d].opacity.toFixed(3)):null;}catch(e){return null;}});"
         "return JSON.stringify({"
         "v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
         "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
         "pin:(p[" + _j.dumps(PARAM) + "]!==undefined)?+p[" + _j.dumps(PARAM) + "]:null,"
         "op:op});}catch(e){return 'ERR:'+e;}})()")

    print('')
    print('=' * 88)
    print('S592 ButtHeart1 的 pin/v/opacity 时序')
    print('=' * 88)

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(2.0)
    print('  idle 基线:', ev(R, 25))

    ev("(()=>{try{window.__l2play('touch_idle11');}catch(e){}return 1;})()", 25)
    for i in range(12):
        time.sleep(0.4)
        print('  t=%.1fs %s' % ((i + 1) * 0.4, ev(R, 25)))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())