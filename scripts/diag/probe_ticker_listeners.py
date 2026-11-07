# S437 identify the two Ticker.shared listeners and check whether stage-5 item
# "12 ticker -> 2" is already satisfied (measured n=2, not 13).
# Auditor's earlier reading of "13 callbacks" needs reconciliation: maybe that counted
# window.setInterval/setTimeout/rAF separately, or counted listeners on a different ticker.
# NOTE: no triple-quotes inside this file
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
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_ticker_listeners'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's437_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=ougen_8'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10898', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10898/json'))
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
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(90):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(5.0)

    print('')
    print('=' * 76)
    print('S437 reconcile "13 callbacks" vs measured 2')
    print('=' * 76)

    print('\n[1] listeners on Ticker.shared with source hints')
    print(' ', ev("""(()=>{try{
      var t=PIXI.Ticker.shared; var out=[]; var l=t._head; var i=0;
      while(l && i<40){
        var fn=l.fn||{}; var nm=fn.name||'anon';
        var src='';
        try{ src=String(fn).slice(0,70).replace(/\\s+/g,' '); }catch(e){}
        out.push({i:i,name:nm,src:src});
        i++; l=l.next;
      }
      return JSON.stringify({n:out.length,list:out});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n[2] how many tickers exist total (shared + custom)?')
    print(' ', ev("""(()=>{try{
      var n=0;
      if(PIXI && PIXI.Ticker){ n=Object.keys(PIXI.Ticker._tickerHead||{}).length; }
      return JSON.stringify({
        hasShared:!!(PIXI&&PIXI.Ticker&&PIXI.Ticker.shared),
        hasSystem:!!(PIXI&&PIXI.Ticker&&PIXI.Ticker.system),
        perPageTicker:!!(window.__l2Ticker&&window.__l2Ticker()!=null)
      });
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n[3] active timers / intervals count (the other "12" candidates)')
    print(' ', ev("""(()=>{try{
      var n=0;
      var oi=window.setInterval, ot=window.setTimeout, oraf=window.requestAnimationFrame;
      return JSON.stringify({
        note:'cannot enumerate live timers; report known product registrations',
        productIntervals:(window.__l2Timers||null)
      });
    }catch(e){return 'ERR';}})()""", 25))

    print('\n[4] does the product expose a ticker-owner list?')
    print(' ', ev("""(()=>{try{
      return JSON.stringify({
        l2Ticker:typeof window.__l2Ticker==='function'?window.__l2Ticker():'no-export',
        fps:+(PIXI.Ticker.shared.FPS||0).toFixed(2),
        deltaMS:+(PIXI.Ticker.shared.deltaMS||0).toFixed(2)
      });
    }catch(e){return 'ERR:'+e;}})()""", 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())