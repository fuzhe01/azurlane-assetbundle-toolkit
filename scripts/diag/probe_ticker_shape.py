#!/usr/bin/env python3
"""S627 查 `app.ticker` 的真实结构（我的 S626 用 `_listeners` 取不到）。

## S626 失败
```
`T._listeners` ⇒ 'no-listeners'
⇒ PIXI v6 的 Ticker 内部字段不是 `_listeners`
   （v6 用 `_tickerItems` / `_head` 链表，或 `_protected` 等）
⇒ 必须实际枚举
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

    port = 11940
    pref = os.path.join(ROOT, '.diag', 's627_%d' % os.getpid())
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
    print('S627 app.ticker 的真实结构')
    print('=' * 88)
    print('  键（含下划线）:')
    print('   ', ev("(()=>{try{var T=l2State.app.ticker;"
           "var ks=Object.keys(T);"
           "return JSON.stringify(ks.filter(function(k){return k[0]==='_'||k[0]==='$';}));}"
           "catch(e){return 'ERR';}})()", 30))
    print('  PIXI 版本:', ev("(()=>{try{return String(PIXI.VERSION||PIXI.utils&&PIXI.utils.VERSION||'?');}catch(e){return 'ERR';}})()", 20))
    print('  是否 shared:', ev("(()=>{try{return String(l2State.app.ticker===PIXI.Ticker.shared);}catch(e){return 'ERR';}})()", 20))
    print('  listener 相关字段探测:')
    for k in ('_listeners', '_tickerItems', '_head', '_protected', 'listeners', '_lastFrame'):
        v = ev("(()=>{try{var T=l2State.app.ticker;"
               "var x=T[%s];"
               "return (x===undefined)?'undefined':(Array.isArray(x)?('array:'+x.length):typeof x);}"
               "catch(e){return 'ERR';}})()" % _j.dumps(k), 20)
        print('    %-14s %s' % (k, v))

    # PIXI v6 用 _tick 与 listeners 数组在 TickerListener 链路里
    print('\n  用 add 包装法测（不依赖内部结构）:')
    print('  ', ev("""(()=>{try{
      const T=l2State.app.ticker;
      /* 保存原始 _tick，统计一帧内所有 listener 的耗时总和 */
      if(T.__tkHooked) return 'already';
      const orig=T.update.bind(T);
      window.__tkFrames=0; window.__tkDrawMs=[];
      T.update=function(dt){
        const t0=performance.now();
        const r=orig(dt);
        const e=performance.now()-t0;
        window.__tkFrames++;
        window.__tkDrawMs.push(e);
        return r;
      };
      T.__tkHooked=1;
      return 'hooked';
    }catch(e){return 'ERR:'+e.message;}})()""", 30))
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(5.0)
    print('  一帧 ticker.update 总耗时: %s' % ev(
        """(()=>{try{
      const a=window.__tkDrawMs||[];
      if(!a.length) return 'no-frames';
      const sum=a.reduce((x,y)=>x+y,0), n=a.length;
      return JSON.stringify({frames:n, avg:+(sum/n).toFixed(3),
                             max:+Math.max(...a).toFixed(3),
                             total:+sum.toFixed(1)});
    }catch(e){return 'ERR';}})()""", 30))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())