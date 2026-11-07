#!/usr/bin/env python3
"""S578 逐步复刻原实现的每一步，定位它在哪一行退出（KEY2ROWS_CACHE？）。"""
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

    port = 11720
    pref = os.path.join(ROOT, '.diag', 's578_%d' % os.getpid())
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
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('')
    print('=' * 86)
    print('S578 逐步复刻原实现的每一步')
    print('=' * 86)

    # ① rows 来源（原实现用 KEY2ROWS_CACHE[sk.key]，不是 __l2Rows()）
    print('\n[① KEY2ROWS_CACHE 是否存在 / sk.key 是否可读]')
    print('  typeof KEY2ROWS_CACHE:', ev("(()=>{try{return typeof KEY2ROWS_CACHE;}catch(e){return 'TDZ-or-undef';}})()", 20))
    print('  rows 计数（若可读）:', ev(
        "(()=>{try{var ks=Object.keys(KEY2ROWS_CACHE||{});"
        "return JSON.stringify({models:ks.length, sample:ks.slice(0,3)});}"
        "catch(e){return 'ERR:'+e;}})()", 25))
    print('  __l2Rows() 计数:', ev(
        "(()=>{try{var r=(typeof window.__l2Rows==='function')?window.__l2Rows():null;"
        "return r? r.length : 'no';}catch(e){return 'ERR';}})()", 25))
    print('  模型 key（从 __l2Rows 的首行 id 反推不了，直接看 listener 行数）:', ev(
        "(()=>{try{var r=(typeof window.__l2Rows==='function')?window.__l2Rows():[];"
        "var n=0;for(var i=0;i<r.length;i++){if(r[i]&&r[i].listener_data) n++;}"
        "return n;}catch(e){return 'ERR';}})()", 25))

    # ② 复刻：matchName / cands / hit
    print('\n[② 复刻 matchName / cands / hit 判定]')
    print('  ', ev(
        "(()=>{try{"
        "var norm=function(s){return String(s).toLowerCase().replace(/_/g,'');};"
        "var matchName=String('touch_drag3').toLowerCase();"
        "var cands=[matchName, norm(matchName)];"
        "var rs=(typeof window.__l2Rows==='function')?window.__l2Rows():[];"
        "var out=[];"
        "for(var i=0;i<rs.length;i++){var r=rs[i];"
        "if(!r||!r.listener_data) continue;"
        "var ld=r.listener_data;"
        "if(Number(ld.type)!==1) continue;"
        "var nm=[];"
        "for(var k=0;k<ld.change.length;k++){nm=ld.change[k][1].map(norm);"
        "var hit=cands.find(function(c){return nm.indexOf(c)>=0;});"
        "out.push({ent:k, nm:nm, hit:(hit||null), val:ld.change[k][2],"
        "tgt:String(r.param||'')});}"
        "}"
        "return JSON.stringify({cands:cands, rows:out.slice(0,6)});}"
        "catch(e){return 'ERR:'+e;}})()", 30))

    # ③ execL 是否真能 put
    print('\n[③ execL 直接 put 冒烟]')
    print('  ', ev(
        "(()=>{try{var f=window.__l2ParamExecRef;var pe=f?f():null;"
        "if(!pe) return 'no-exec';var n0=(window.__l2ListenerApplied||0);"
        "pe.put('dxbz4', 1, (window.__l2PSTATE||30));"
        "return JSON.stringify({ok:true, keys:Object.keys(pe).slice(0,6)});}"
        "catch(e){return 'ERR:'+e;}})()", 30))
    time.sleep(2.0)
    print('  参数 v:', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex('dxbz4');"
           "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())