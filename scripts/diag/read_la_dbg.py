#!/usr/bin/env python3
"""S582 读 `__l2LADbg`：原实现到底卡在哪一步。"""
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

    port = 11780
    pref = os.path.join(ROOT, '.diag', 's582_%d' % os.getpid())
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
    print('S582 打开诊断开关，直接调原实现')
    print('=' * 88)
    print('  开开关:', ev("(()=>{window.__l2LADbgOn=1; window.__l2LADbg=null; window.__l2LADbgArr=[]; return 1;})()", 20))
    r = ev("(()=>{try{var f=window.__l2ListenerApply;"
           "var ret=f(1, {actionName:'touch_drag3', idle:0, draw:'', param:null});"
           "return JSON.stringify({ret:ret, arr:window.__l2LADbgArr});}"
           "catch(e){return 'ERR:'+e;}})()", 30)
    print('  结果:', r)

    print('\n  === 再试通道 2（区名）===')
    ev("(()=>{window.__l2LADbg=null; window.__l2LADbgArr=[]; return 1;})()", 20)
    r2 = ev("(()=>{try{var f=window.__l2ListenerApply;"
            "var ret=f(2, {draw:'TouchDrag3', actionName:'', idle:0, param:null});"
            "return JSON.stringify({ret:ret, arr:window.__l2LADbgArr});}"
            "catch(e){return 'ERR:'+e;}})()", 30)
    print('  结果:', r2)

    print('\n  === 检查 rows 里到底有没有 listener_data ===')
    print('  ', ev(
        "(()=>{try{"
        "var ks=Object.keys(KEY2ROWS_CACHE||{});"
        "var out={};"
        "for(var i=0;i<ks.length;i++){var rs=KEY2ROWS_CACHE[ks[i]]||[];"
        "var n=0;for(var j=0;j<rs.length;j++){if(rs[j]&&rs[j].listener_data) n++;}"
        "if(n) out[ks[i]]=n;}"
        "return JSON.stringify(out);}catch(e){return 'ERR:'+e;}})()", 35))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())