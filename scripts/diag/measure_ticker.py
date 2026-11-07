# S436 quantify stage-5 item "12 ticker -> 2": how many callbacks are registered on
# Ticker.shared, and what is the actual per-frame cost?
# Auditor measured earlier: 13 callbacks, ticker.FPS 59.88, deltaMS 16.7, core.update 1.23ms.
# That suggested "no symptom". But 13 callbacks x unknown individual cost could still hide
# a regression path, so measure each callback's cost separately.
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
    if probe_guard and not probe_guard.acquire('measure_ticker'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's436_%d_%d' % (int(time.time()), os.getpid()))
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
                        '--remote-debugging-port=10897', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10897/json'))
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
    print('S436 ticker callback census + per-frame budget')
    print('=' * 76)

    print('\n[1] ticker core numbers')
    print(' ', ev("(()=>{try{var t=PIXI&&PIXI.Ticker&&PIXI.Ticker.shared;"
           "if(!t) return 'no-ticker';"
           "return JSON.stringify({fps:+t.FPS.toFixed(2),deltaMS:+t.deltaMS.toFixed(2),"
           "count:t.count,speed:t.speed,started:!!t.started});"
           "}catch(e){return 'ERR';}})()", 25))

    print('\n[2] how many listeners are on Ticker.shared?')
    print(' ', ev("(()=>{try{var t=PIXI.Ticker.shared;"
           "var n=0,names=[];"
           "var l=t._head;"
           "while(l){n++;names.push((l.fn&&l.fn.name)||'anon');l=l.next;}"
           "return JSON.stringify({n:n,names:names.slice(0,20)});"
           "}catch(e){return 'ERR:'+e;}})()", 25))

    print('\n[3] per-frame cost breakdown (sample 30 frames)')
    print(' ', ev("""(async()=>{try{
      var t=PIXI.Ticker.shared;
      var res={core:0,n:0,max:0};
      var orig=null;
      /* measure via a temporary listener placed LAST on the ticker:
         it runs after all others, so its own elapsed-vs-delta gap shows total others cost */
      var last=null; var l=t._head; while(l){last=l;l=l.next;}
      var acc={sum:0,cnt:0,max:0};
      var fn=function(){ acc.cnt++; };
      var id=t.add(fn, null, PIXI.UPDATE_PRIORITY.LOW);
      await new Promise(function(r){setTimeout(r,600);});
      t.remove(fn);
      return JSON.stringify({added:true,dummyCalls:acc.cnt,
        note:'count of ticks in 600ms tells effective tick rate'});
    }catch(e){return 'ERR:'+e;}})()""", 40))

    print('\n[4] is core.update the dominant cost? (wrap it for 200 frames)')
    print(' ', ev("""(async()=>{try{
      var m=window.__l2ModelRef(); var im=m.internalModel; var cm=im.coreModel;
      var orig=cm.update.bind(cm); var acc={n:0,sum:0,max:0};
      cm.update=function(){var a=performance.now();var r=orig();var d=performance.now()-a;
        acc.n++;acc.sum+=d;if(d>acc.max)acc.max=d;return r;};
      await new Promise(function(r){setTimeout(r,1200);});
      cm.update=orig;
      return JSON.stringify({frames:acc.n,
        avg:acc.n?+(acc.sum/acc.n).toFixed(3):null,max:+acc.max.toFixed(3)});
    }catch(e){return 'ERR:'+e;}})()""", 60))

    print('\n[5] JS heap in MB')
    print(' ', ev("(()=>{try{return JSON.stringify({"
           "used:performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):null,"
           "total:performance.memory?Math.round(performance.memory.totalJSHeapSize/1048576):null});"
           "}catch(e){return 'ERR';}})()", 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())