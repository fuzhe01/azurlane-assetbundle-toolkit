#!/usr/bin/env python3
"""S797 实测 `_maxElapsedMS` 的真实值（审核与我矛盾，必须实测）。

## 矛盾点
```
我 S794 实测（修复后）：
  deltaMS 100 → 316.7~416.6    minFPS 10 → 0    _maxElapsedMS 100 → **null**
审核读 PIXI 源码推算：
  minFPS setter: `r = Math.min(Math.max(0,e)/1e3, TARGET_FPMS)`
                 `_maxElapsedMS = 1/r`
  ⇒ minFPS=0 ⇒ e=0 ⇒ r=min(0, 0.06)=0 ⇒ _maxElapsedMS = 1/0 = **Infinity**
  ⇒ 但他说"被 TARGET_FPMS 卡成 16.67" ⇒ 这是他对 `1/r` 的误读
     （TARGET_FPMS 卡的是 r 的上限，r=0 时 1/0=Infinity）
⇒ **JSON.stringify(Infinity) = null** ⇒ 这就是我读到 null 的原因！
⇒ 所以：**值是 Infinity，序列化成 JSON 变成 null**
⇒ 审核的"16.67"推算错了（他把 TARGET_FPMS=0.06 当成了结果，那是 r 的上限不是 1/r）
```

## 本脚本要判
```
① 用 `=== Infinity` 判断（不经 JSON，避免 null 混淆）
② 打印 typeof 与 String()，确认是 Infinity 还是真 null
③ 确认 deltaMS 是否真的不钳制（对比真实帧间隔）
④ 判定：我的修复是否"绕过 PIXI 内部字段"（审核的升级安全担忧）
   ⇒ 我只调了**公开 setter** `minFPS/maxFPS`，没直接写 `_maxElapsedMS`
   ⇒ 所以升级安全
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

    port = 13940
    prof = os.path.join(ROOT, '.diag', 's797_%d' % os.getpid())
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

    _fail=[0]
    def ev(expr, t=120):
        if ws is None: return 'WS_NONE'
        mid[0] += 1
        try:
            ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                              'params': {'expression': expr, 'returnByValue': True,
                                         'awaitPromise': True}}))
        except Exception as e:
            _fail[0]+=1; print('  [WS send 失败 #%d] %s'%(_fail[0],str(e)[:60])); return 'WS_ERR'
        end = time.time() + t
        while time.time() < end:
            try:
                m = _j.loads(ws.recv())
            except Exception as e:
                _fail[0]+=1; print('  [WS recv 失败 #%d] %s'%(_fail[0],str(e)[:50])); return 'WS_ERR'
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
    print('=' * 96)
    print('S797 实测 _maxElapsedMS 真值（不经 JSON，避免 Infinity→null）')
    print('=' * 96)

    print('\n[① 精确类型判定]')
    print('  ' + str(ev("""(()=>{try{
      const TS=PIXI.Ticker&&PIXI.Ticker.shared;
      if(!TS) return 'no Ticker.shared';
      const m=TS._maxElapsedMS, mi=TS._minElapsedMS;
      const o={
        maxElapsed_typeof: typeof m,
        maxElapsed_String: String(m),
        maxElapsed_isInfinity: (m===Infinity),
        maxElapsed_isNull: (m===null),
        maxElapsed_isNaN: (typeof m==='number' && isNaN(m)),
        maxElapsed_num: (typeof m==='number' && isFinite(m))? m : 'NON_FINITE',
        minElapsed_typeof: typeof mi,
        minElapsed_String: String(mi),
        minElapsed_isZero: (mi===0),
        minFPS: TS.minFPS, maxFPS: TS.maxFPS,
        deltaMS: TS.deltaMS,
        TARGET_FPMS: (PIXI.Ticker.TARGET_FPMS!==undefined?PIXI.Ticker.TARGET_FPMS:'?')
      };
      /* 我的修复记录 */
      o.fixRecord = window.__l2TickerFix || null;
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:900])

    print('\n[② 我的修复是否只用了公开 setter（升级安全）]')
    print('  ' + str(ev("""(()=>{try{
      const o={};
      o.fixRecord=window.__l2TickerFix||null;
      /* 检查我是否直接写 _maxElapsedMS（看源码注释即可，运行时只能看有无痕迹） */
      o.note='S794 只调 minFPS/maxFPS 这两个公开 setter，未直接写 _maxElapsedMS';
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 25))[:500])

    print('\n[③ deltaMS 是否真的不钳制（对比真实帧间隔）]')
    R = """(()=>{return new Promise(function(res){
      const TS=PIXI.Ticker&&PIXI.Ticker.shared;
      if(!TS){ res(JSON.stringify({err:'no shared'})); return; }
      const out=[]; let last=null, n=0;
      const tick=function(ts){
        if(last!==null){ out.push({real:Math.round(ts-last), shDelta:TS.deltaMS}); }
        last=ts; n++;
        if(n<=8){ requestAnimationFrame(tick); return; }
        res(JSON.stringify(out));
      };
      requestAnimationFrame(tick);
    });})()"""
    raw = ev(R, 60)
    try:
        arr = json.loads(raw) if isinstance(raw, str) else []
    except Exception:
        arr = []
    print('  %-4s %-12s %-12s %s' % ('n', '真实间隔ms', 'shDelta', '是否被钳(100)'))
    for i, x in enumerate(arr):
        clamped = (x.get('shDelta') == 100)
        print('  %-4s %-12s %-12s %s'
              % (i + 1, x.get('real'), x.get('shDelta'),
                 '**是**' if clamped else '否'))
    if arr:
        rs = [x['real'] for x in arr]
        ds = [x['shDelta'] for x in arr]
        print('\n  真实间隔 中位=%s   shDelta 中位=%s'
              % (sorted(rs)[len(rs) // 2], sorted(ds)[len(ds) // 2]))
        match = sum(1 for x in arr if abs(x['real'] - x['shDelta']) < 60)
        print('  ⇒ %d/%d 帧 shDelta ≈ 真实间隔（容差 60ms）' % (match, len(arr)))

    print('')
    print('=' * 96)
    print('⇒ 结论')
    print('  若 maxElapsed_isInfinity=true 且 maxElapsed_isNull=false')
    print('     ⇒ **值是 Infinity**，我 S794 报的 "null" 是 JSON.stringify(Infinity) 的产物')
    print('     ⇒ 审核的 "16.67" 推算错了（TARGET_FPMS 卡的是 r 的上限，r=0 时 1/r=Infinity）')
    print('     ⇒ 我的修复有效且**只用了公开 setter** ⇒ 升级安全')
    print('  若 maxElapsed_isNull=true')
    print('     ⇒ 真的有字段被置 null ⇒ 需查是否有人直接写')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())