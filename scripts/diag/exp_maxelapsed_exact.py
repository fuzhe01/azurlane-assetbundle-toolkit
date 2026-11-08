#!/usr/bin/env python3
"""S798 最简确认：`_maxElapsedMS` 到底是 Infinity 还是 null / 16.67。

## 背景（S797 已得关键数据，只差类型判定）
```
S797 实测 [②③]：
  fixRecord.after._maxElapsedMS = **null**（经 JSON）
  deltaMS: 100（钳制）→ **433.4**，8/8 帧 shDelta ≈ 真实间隔（容差 60ms）
  ⇒ **钳制确实消失了**（否则 deltaMS 会恒 100）
  ⇒ 但"消失"是因为 Infinity 还是因为被设成 null？**必须区分**

审核推算（读 PIXI 源码）：
  minFPS setter: r = Math.min(Math.max(0,e)/1e3, TARGET_FPMS)
                 _maxElapsedMS = 1/r
  ⇒ 若 e=0 ⇒ r = min(0, 0.06) = 0 ⇒ 1/0 = **Infinity**
  ⇒ 审核说"被 TARGET_FPMS 卡成 16.67" ⇒ 这是**误读**：TARGET_FPMS 卡的是 r 的
     **上限**（r ≤ 0.06），r=0 时 1/r = Infinity，不是 16.67

⇒ 我的判断：值是 **Infinity**，JSON.stringify(Infinity) = **null**
⇒ 若成立 ⇒ 我的修复只用了公开 setter（minFPS/maxFPS）⇒ 升级安全
   且钳制消失的原因就是 _maxElapsedMS=Infinity ⇒ 有因果链
```

## 本脚本只做一件事
```
用 `===Infinity`、`typeof`、`String()`、`isFinite()` 四个角度判定，
**并且不经 JSON.stringify 传回**（用逗号拼接字符串）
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

    port = 13960
    prof = os.path.join(ROOT, '.diag', 's798_%d' % os.getpid())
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
    fail = [0]

    def ev(expr, t=120):
        if ws is None:
            return 'WS_NONE'
        mid[0] += 1
        try:
            ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                              'params': {'expression': expr, 'returnByValue': True,
                                         'awaitPromise': True}}))
        except Exception as e:
            fail[0] += 1
            return 'SEND_ERR'
        end = time.time() + t
        while time.time() < end:
            try:
                m = _j.loads(ws.recv())
            except Exception:
                fail[0] += 1
                return 'RECV_ERR'
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:200]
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
    print('=' * 92)
    print('S798 精确判定 _maxElapsedMS（字符串拼接，不经 JSON）')
    print('=' * 92)

    # 用字符串拼接返回，避免 Infinity→null
    EXPR = """(()=>{try{
      const TS=PIXI.Ticker&&PIXI.Ticker.shared;
      if(!TS) return 'NO_TICKER_SHARED';
      const m=TS._maxElapsedMS;
      const parts=[
        'typeof='+typeof m,
        'String='+String(m),
        'isInfinity='+(m===Infinity),
        'isNull='+(m===null),
        'isFinite='+(typeof m==='number'?isFinite(m):'N/A'),
        'numValue='+(typeof m==='number'&&isFinite(m)?m:'NON_FINITE'),
        'minFPS='+TS.minFPS,
        'maxFPS='+TS.maxFPS,
        'deltaMS_now='+TS.deltaMS,
        'TARGET_FPMS='+(PIXI.Ticker.TARGET_FPMS!==undefined?PIXI.Ticker.TARGET_FPMS:'NA'),
        'fixOk='+(window.__l2TickerFix?window.__l2TickerFix.ok:'NA')
      ];
      return parts.join(' | ');
    }catch(e){return 'ERR:'+e.message;}})()"""
    out = ev(EXPR, 30)
    print('\n[判定结果]')
    print('  %s' % str(out))

    # 二次确认：主动试探 setter 行为（在页面里做一次对照，然后还原）
    print('\n[setter 行为对照实验（验证审核的 16.67 说法）]')
    EXPR2 = """(()=>{try{
      const TS=PIXI.Ticker&&PIXI.Ticker.shared;
      if(!TS) return 'NO_TICKER';
      const out=[];
      const snap=function(tag){
        const m=TS._maxElapsedMS;
        out.push(tag+': minFPS='+TS.minFPS+' maxFPS='+TS.maxFPS
                 +' _maxElapsedMS='+String(m)
                 +' isInf='+(m===Infinity)+' num='+(isFinite(m)?m:'NON_FINITE'));
      };
      snap('当前');
      /* 设 minFPS=10 复现默认 */
      TS.minFPS=10; snap('minFPS=10');
      /* 设 minFPS=0 */
      TS.minFPS=0;  snap('minFPS=0');
      /* 设 minFPS=60 */
      TS.minFPS=60; snap('minFPS=60');
      /* 还原成不钳制 */
      TS.maxFPS=0; TS.minFPS=0; snap('还原(minFPS=0,maxFPS=0)');
      return out.join(' || ');
    }catch(e){return 'ERR:'+e.message;}})()"""
    out2 = ev(EXPR2, 30)
    print('  %s' % str(out2))

    print('')
    print('=' * 92)
    print('⇒ 判据')
    print('  · 若 "当前" 行 isInf=true ⇒ **值是 Infinity**，S794 报的 null 是 JSON 产物')
    print('    ⇒ 我的修复有效，且只用公开 setter ⇒ 升级安全')
    print('  · 若 "minFPS=0" 行 num≈16.67 ⇒ **审核对，我错** ⇒ 必须改方案 A')
    print('  · 若 "minFPS=0" 行 isInf=true ⇒ **审核的 16.67 推算错**')
    print('=' * 92)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())