#!/usr/bin/env python3
"""S577 直接自测原实现 `__l2ListenerApply(1, ctx)` 的返回与内部行为。

## 目的
```
verify_origin_listener 实测：play('touch_drag3') 后 __l2ListenerApplied 恒 0
⇒ 但依赖全在（__l2ParamExecRef L8619 / __l2RelFix L8767 / __l2PSTATE L8620）
⇒ 必须直接调它，看：
   · 返回 true/false?
   · 若不返回，是哪一步 continue 掉的（通道 / 名字 / val / tgt）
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
PARAM = 'dxbz4'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11700
    pref = os.path.join(ROOT, '.diag', 's577_%d' % os.getpid())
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('\n[① 依赖可用性]')
    for nm in ('__l2ListenerApply', '__l2ParamExecRef', '__l2RelFix', '__l2PSTATE'):
        print('  %-20s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))
    print('  __l2PSTATE 值:', ev("(window.__l2PSTATE===undefined?'undef':window.__l2PSTATE)", 20))
    print('  __l2ParamExecRef() =>', ev(
        "(()=>{try{var f=window.__l2ParamExecRef;return f? String(typeof f()): 'no';}catch(e){return 'ERR';}})()", 20))

    print('\n[② 直接调原实现，通道 1，actionName=touch_drag3]')
    r = ev("(()=>{try{var f=window.__l2ListenerApply;"
           "if(!f) return 'no-export';"
           "var n0=(window.__l2ListenerApplied||0);"
           "var ret=f(1, {actionName:'touch_drag3', idle:0, draw:'', param:null});"
           "var n1=(window.__l2ListenerApplied||0);"
           "return JSON.stringify({ret:ret, n0:n0, n1:n1});}"
           "catch(e){return 'ERR:'+e;}})()", 30)
    print('  =>', r)

    print('\n[③ 检查 rows 的 listener_data 与匹配条件]')
    print('  ', ev(
        "(()=>{try{var rs=(typeof window.__l2Rows==='function')?window.__l2Rows():null;"
        "if(!rs) return 'no-rows';"
        "var out=[];"
        "for(var i=0;i<rs.length;i++){var r=rs[i];"
        "if(!r||!r.listener_data) continue;"
        "var ld=r.listener_data;"
        "out.push({param:String(r.param||''), ldType:ld.type, n:((ld.change)||[]).length,"
        "names:((ld.change&&ld.change[0])?ld.change[0][1]:null)});}"
        "return JSON.stringify(out.slice(0,6));}catch(e){return 'ERR:'+e;}})()", 30))

    print('\n[④ 通道 1 的 matchName 应为 "touch_drag3"（小写）')
    print('  ctx.actionName 大写形式测试:', ev(
        "(()=>{try{var f=window.__l2ListenerApply;"
        "var n0=(window.__l2ListenerApplied||0);"
        "f(1, {actionName:'touch_drag3'});"
        "return JSON.stringify({n0:n0, n1:(window.__l2ListenerApplied||0)});}"
        "catch(e){return 'ERR';}})()", 30))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())