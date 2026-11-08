#!/usr/bin/env python3
"""S706 直接查 l2wrap 为何为 null（怀疑页面停在非单模型视图）。"""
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13420
    prof = os.path.join(ROOT, '.diag', 's706_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=ougen_8'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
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

    def ev(expr, t=180):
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
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=ougen_8', budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 90)
    print('S706 l2wrap 排查')
    print('=' * 90)
    print('  URL:', ev("location.search", 20))
    print('  l2wrap:', ev("(()=>{var e=document.getElementById('l2wrap');"
          "return e? 'EXISTS '+e.clientWidth+'x'+e.clientHeight : 'NULL';})()", 20))
    print('  含 l2 的 id:', ev("""(()=>{try{
      return JSON.stringify([].slice.call(document.querySelectorAll('[id]'))
        .map(function(e){return e.id;}).filter(function(x){
          return x.toLowerCase().indexOf('l2')===0;}).slice(0,20));
    }catch(e){return 'ERR';}})()""", 25))
    print('  body 前 8 个直接子节点:', ev("""(()=>{try{
      return JSON.stringify([].slice.call(document.body.children)
        .map(function(e){return (e.tagName||'?')+'#'+(e.id||'');}).slice(0,10));
    }catch(e){return 'ERR';}})()""", 25))
    print('  mdl 的 canvas:', ev("""(()=>{try{
      const c=l2State.app.view;
      return c? ('canvas '+c.width+'x'+c.height) : 'no-view';
    }catch(e){return 'ERR';}})()""", 25))
    print('  mdl.parent 类型:', ev("""(()=>{try{
      const m=l2State.app.stage.children[0];
      return m&&m.parent? String(m.parent.constructor&&m.parent.constructor.name) : 'no-parent';
    }catch(e){return 'ERR';}})()""", 25))
    print('  __l2ErrLog:', ev("(()=>{try{return JSON.stringify((window.__l2ErrLog||[]).slice(-5));}"
          "catch(e){return 'ERR';}})()", 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())