#!/usr/bin/env python3
"""S793 决定性：`PIXI.Ticker.shared` 的 deltaMS 恒为 100 ⇒ motion 时钟被钉住。

## 🔴 S792 已定位到的链条（逐字核实）
```
vendor L193822:  tickerRef.shared.add(this.onTickerUpdate, this)
    ⇒ **用的是 `PIXI.Ticker.shared`（全局共享），不是 app.ticker**
vendor onTickerUpdate():
    onTickerUpdate() { this.update(tickerRef.shared.deltaMS); }
    update(dt) { this.deltaTime += dt; this.elapsedTime += dt; }
vendor L198182:
    if (this.deltaTime) { this.internalModel.update(this.deltaTime, this.elapsedTime); ... }
vendor L215154:
    update(dt, now) { dt /= 1e3; now /= 1e3; ... motionManager.update(coreModel, now); }

⇒ motion 的 now = elapsedTime/1000
⇒ elapsedTime 由 `Ticker.shared.deltaMS` 累加
```

## S792 实测（决定性数据）
```
每帧 now 增量: 中位=**0.1000**  最小=0.1000  最大=0.1000   ← **恒定 100ms**
每帧真实增量: 中位=**0.5642**  最小=0.3094  最大=0.6104
⇒ 比值 = **0.1815** ⇒ motion 时钟慢 5.5 倍
⇒ 且 `now` 序列 6.1461 / 6.2461 / 6.3461 … ⇒ 每次 +0.1000
⇒ **`Ticker.shared.deltaMS` 恒为 100ms**
```

## 同时排除的两项（S792）
```
② afterMotion == beforeModel（0/11 对不同）⇒ **中间无人写**
③ stateApply 未 put（cells.has=false）⇒ 不是 stateApply
⇒ 所以不是"曲线被覆盖"，而是**曲线的时间走得慢**
```

## 本脚本要判的
```
① `PIXI.Ticker.shared` 的 deltaMS / FPS / started / _maxElapsedMS / minFPS / maxFPS
   ⇒ 若 deltaMS 恒 100 而 app.ticker.deltaMS ≈300 ⇒ **两个 ticker 驱动频率不同**
② 谁在驱动 Ticker.shared ⇒ 若没人 update() ⇒ 它的 deltaMS 是不动值/兜底值
③ 是否产品某处把 Ticker.shared 的 maxFPS 设成了 10（1000/100）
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

    port = 13920
    prof = os.path.join(ROOT, '.diag', 's793_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', URL + '?ship=' + MODEL],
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
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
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
                    return 'EXC:' + str(d.get('description') or '')[:220]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(8.0)

    print('')
    print('=' * 98)
    print('S793 PIXI.Ticker.shared vs app.ticker（motion 时钟溯源）')
    print('=' * 98)

    print('\n[① 两个 ticker 的状态对比]')
    print('  ' + str(ev("""(()=>{try{
      const out={};
      const T=(window.PIXI&&window.PIXI.Ticker)||null;
      if(!T){ out.err='no PIXI.Ticker'; return JSON.stringify(out); }
      const sh=T.shared;
      const snap=function(t){
        if(!t) return null;
        return {deltaMS:t.deltaMS, deltaTime:t.deltaTime, elapsedMS:t.elapsedMS,
                FPS:+((t.FPS||0).toFixed(2)), started:!!t.started,
                lastTime:+t.lastTime||0,
                minFPS:t.minFPS, maxFPS:t.maxFPS,
                _minElapsedMS:t._minElapsedMS, _maxElapsedMS:t._maxElapsedMS,
                count:t.count,
                listenerN:(function(){let n=0,p=t._head;while(p&&p.next!==t._head){n++;p=p.next;}return n;})()};
      };
      out.shared=snap(sh);
      /* app.ticker */
      let app=null;
      try{ app=window.__l2PixiApp||window.__l2App||null; }catch(e){}
      if(!app){ try{ const m=window.__l2ModelRef(); app=m&&m.parent&&m.parent.parent; }catch(e){} }
      out.appTicker=snap(app&&app.ticker);
      out.sameObject=(app&&app.ticker)===sh;
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 40))[:1400])

    print('\n[② 连续 6 次采样（看两个 ticker 的 deltaMS 是否稳定不同）]')
    R = """(()=>{return new Promise(function(res){
      const T=(window.PIXI&&window.PIXI.Ticker)||null;
      const sh=T&&T.shared;
      let app=null;
      try{ const m=window.__l2ModelRef(); app=m&&m.parent&&m.parent.parent; }catch(e){}
      const out=[];
      let n=0;
      const tick=function(){
        n++;
        out.push({n:n, real:Math.round(performance.now()),
                  shDelta: sh?sh.deltaMS:null,
                  shElapsed: sh?sh.elapsedMS:null,
                  shCount: sh?sh.count:null,
                  appDelta: (app&&app.ticker)?app.ticker.deltaMS:null,
                  appElapsed: (app&&app.ticker)?app.ticker.elapsedMS:null,
                  appCount: (app&&app.ticker)?app.ticker.count:null});
        if(n<6){ requestAnimationFrame(tick); return; }
        res(JSON.stringify(out));
      };
      requestAnimationFrame(tick);
    });})()"""
    raw = ev(R, 60)
    try:
        arr = json.loads(raw) if isinstance(raw, str) else []
    except Exception:
        print('  解析失败:', str(raw)[:200]); arr = []
    print('  %-4s %-10s %-10s %-12s %-10s %-12s' % ('n', 'real', 'shDelta', 'shElapsed', 'appDelta', 'appElapsed'))
    for x in arr:
        print('  %-4s %-10s %-10s %-12s %-10s %-12s'
              % (x.get('n'), x.get('real'), x.get('shDelta'),
                 x.get('shElapsed'), x.get('appDelta'), x.get('appElapsed')))
    if len(arr) >= 2:
        dsh = [arr[i]['shDelta'] for i in range(1, len(arr)) if arr[i].get('shDelta') is not None]
        dap = [arr[i]['appDelta'] for i in range(1, len(arr)) if arr[i].get('appDelta') is not None]
        if dsh:
            print('\n  ⇒ Ticker.shared.deltaMS 取值: %s' % dsh)
        if dap:
            print('  ⇒ app.ticker.deltaMS 取值: %s' % dap)

    print('\n[③ 谁在驱动 Ticker.shared]')
    print('  ' + str(ev("""(()=>{try{
      const T=(window.PIXI&&window.PIXI.Ticker)||null;
      const sh=T&&T.shared;
      if(!sh) return 'no shared';
      const o={started:!!sh.started, autoStart:!!sh.autoStart,
               hasRAF:typeof sh._requestId!=='undefined'?sh._requestId:null,
               count:sh.count, FPS:sh.FPS};
      /* 是否有产品代码 add 了 listener 到 shared */
      let n=0, p=sh._head;
      while(p && p.next!==sh._head){ n++; p=p.next; }
      o.listenerN=n;
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:400])

    print('')
    print('=' * 98)
    print('⇒ 判据')
    print('  A) 若 Ticker.shared.deltaMS 恒 100 而 app.ticker.deltaMS ≈300')
    print('     ⇒ 两个 ticker 不同源 ⇒ motion 用 shared ⇒ **时钟慢 3 倍**')
    print('     ⇒ 修法：让 Live2DModel 用 app.ticker（或把 shared 驱动起来）')
    print('  B) 若 shared.started=false ⇒ 它没在自动跑 ⇒ deltaMS 是上次残留')
    print('  C) 若 shared.maxFPS=10 ⇒ 1000/10=100ms ⇒ **直接命中 100 这个数**')
    print('=' * 98)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())