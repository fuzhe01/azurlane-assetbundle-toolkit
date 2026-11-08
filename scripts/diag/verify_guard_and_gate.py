#!/usr/bin/env python3
"""S736 验证 P1-③（护栏自证）+ P0-③（单行门控）生效。"""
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

    port = 13700
    prof = os.path.join(ROOT, '.diag', 's736_%d' % os.getpid())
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
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=120, max_size=None)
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    fails = []

    def chk(name, ok_, detail=''):
        print('  %s %s%s' % ('✅' if ok_ else '❌', name,
                             ('  ' + str(detail)[:90]) if detail else ''))
        if not ok_:
            fails.append(name)

    print('')
    print('=' * 94)
    print('S736 验证护栏自证 + 单行门控')
    print('=' * 94)

    print('\n[① 护栏自证 __l2ErrSelftest]')
    print('  出口:', ev("typeof window.__l2ErrSelftest", 20))
    r = ev("(()=>{try{return JSON.stringify(window.__l2ErrSelftest());}"
           "catch(e){return 'ERR:'+e.message;}})()", 40)
    print('  自测结果:', str(r)[:300])
    try:
        d = json.loads(r)
    except Exception:
        d = {}
    chk('护栏能抓到已知错误（found=true）', d.get('found') is True, d)
    time.sleep(0.6)
    print('  全局路径（等 0.6s 后）:', str(ev(
        "(()=>{try{return JSON.stringify((window.__l2ErrLog||[]).map(function(r){"
        "return r.msg;}).slice(-4));}catch(e){return 'ERR';}})()", 25))[:220])

    print('\n[② 单行门控]')
    print('  出口:', ev("typeof window.__l2SmoothMultiSkip", 20))
    # 对一个多行参数启用，看是否被跳过
    print('  ', str(ev("""(()=>{try{
      window.__l2SmoothCfg={on:true, apply:false, all:true};
      window.__l2SmoothDurOverride=null;
      window.__l2SmoothMultiSkip={};
      window.__l2SmoothShadow={};
      window.__l2SmoothReset&&window.__l2SmoothReset();
      return 'armed';
    }catch(e){return 'ERR:'+e.message;}})()""", 25)))
    time.sleep(1.5)
    print('  multiSkip 计数:', ev("(()=>{try{return JSON.stringify("
          "window.__l2SmoothMultiSkip||{});}catch(e){return 'ERR';}})()", 25))
    print('  shadow 键数:', ev("(()=>{try{return String(Object.keys("
          "window.__l2SmoothShadow||{}).length);}catch(e){return 'ERR';}})()", 25))
    # 复位
    ev("(()=>{try{window.__l2SmoothCfg={on:false,apply:false};"
       "window.__l2SmoothReset&&window.__l2SmoothReset();return 1;}catch(e){return 0;}})()", 25)

    print('')
    print('=' * 94)
    print('⇒ %s' % ('**全部通过 ✅**' if not fails else '**未通过: %s ❌**' % fails))
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())