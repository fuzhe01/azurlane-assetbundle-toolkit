#!/usr/bin/env python3
"""S532 精确诊断：`_initOvParams` 是否被填充、`_pid531` 是否算对。

## 已知（diag_pstate_conflict 实测，S531 修完后仍未变）
```
wuqi_3/touch_drag7 : before v=180 saved=180 dv=**-180**   after v=-180 saved=-180
gaoxiong_7/Touch_drag9 : before v=2 saved=2 dv=2          after v=1 saved=1
mingji_2/ParamBox : before v=**0** saved=0 dv=0           after 0
⇒ 三种不同的失败模式，必须分别查
```

## 本脚本要读的运行时状态
```
① `_initOvParams` 的内容（是否含目标 pid）
② `_initOvDone` / `__l2InitOverrideN` / `__l2InitOverrideModel`
③ 目标参数的 `_parameterIds[i]` 原始字符串（看是否带 'Parameters/' 前缀 ⇒ 我的比较可能失配）
```
"""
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
MODEL = 'wuqi_3'
PARAM = 'touch_drag7'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json

    port = 11490
    pref = os.path.join(ROOT, '.diag', 's532_%d' % os.getpid())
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
    for _ in range(90):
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
        print('FAIL: CDP')
        CT.kill_tree(proc.pid, profile=pref)
        return 3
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
                    return 'EXC:' + str(d.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('')
    print('=' * 84)
    print('S532 %s / %s 运行时状态' % (MODEL, PARAM))
    print('=' * 84)

    print('\n[① 初始化计数器]')
    print(' ', ev("(()=>{try{return JSON.stringify({"
           "initN:window.__l2InitOverrideN||0,"
           "initModel:window.__l2InitOverrideModel||'',"
           "initErr:window.__l2InitOverrideErr||''});}catch(e){return 'ERR';}})()", 25))

    print('\n[② _initOvParams 内容（S531 加的集合）')
    print(' ', ev("(()=>{try{"
           "var S=window.__l2InitOvParamsDbg;"
           "return JSON.stringify({hasDbg:!!S,"
           "size:S&&S.size?S.size:null,"
           "items:S&&S.size?Array.from(S).slice(0,10):null});}"
           "catch(e){return 'ERR:'+e;}})()", 25))

    print('\n[③ 目标参数的 raw _parameterIds（看前缀）')
    print(' ', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex(" + json.dumps(PARAM) + ");"
           "var ids=c._parameterIds;"
           "var raw=(ids&&pi>=0)?String(ids[pi]):null;"
           "var sp=c._savedParameters;"
           "return JSON.stringify({ix:pi, rawId:raw,"
           "stripped:raw?String(raw).replace('Parameters/',''):null,"
           "v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
           "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
           "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
           "hasInitOvFlag:!!(window.__l2InitOvParams&&window.__l2InitOvParams.has)});}"
           "catch(e){return 'ERR:'+e;}})()", 25))

    print('\n[④ 是否有任何出口暴露 _initOvParams]')
    print(' ', ev("(()=>{try{var ks=[];"
           "for(var k in window){if(/initOv|InitOv/i.test(k)) ks.push(k);}"
           "return JSON.stringify(ks);}catch(e){return 'ERR';}})()", 25))

    print('\n[⑤ 播一个动作后再看]')
    ev("(()=>{try{window.__l2play('touch_drag1');}catch(e){}return 1;})()", 25)
    time.sleep(3.0)
    print(' ', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex(" + json.dumps(PARAM) + ");"
           "var sp=c._savedParameters;"
           "return JSON.stringify({v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
           "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null});}"
           "catch(e){return 'ERR';}})()", 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.5)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())