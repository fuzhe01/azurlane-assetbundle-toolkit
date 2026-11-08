#!/usr/bin/env python3
"""S710 影子模式（修正）：测产品 `paramExec.put` 路径的平滑行为。

## S709 的两个缺陷
```
① 选了 Stock1（v0=1）而 target 也是 1 ⇒ 看不出变化
② 直接写 core 而不是走产品 `__l2ParamExecPut` ⇒ 测的不是产品路径
```

## 本脚本
```
① 选 v0 ≠ target 的参数（Stock2: v=0 → 写 1）
② 走产品出口 `__l2ParamExecPut(name, value)`（这才是产品的写入路径）
③ 页面内 rAF 逐帧采样（避免 CDP 往返延迟）
④ 判据：
   首帧即到终值 ⇒ 无平滑层（需新建）
   有中间值     ⇒ 已有平滑（查是谁）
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

    port = 13520
    prof = os.path.join(ROOT, '.diag', 's710_%d' % os.getpid())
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 96)
    print('S710 测产品 paramExec.put 路径的平滑行为')
    print('=' * 96)

    # A. 先复位到 0，再 put 1，逐帧采样
    PROBE = """(()=>{try{
      const core=window.__l2CoreRef();
      const NM='Stock2', TGT=1.0;
      const ix=core.getParameterIndex(NM);
      if(ix<0) return 'no-idx';
      const f=window.__l2ParamExecPut;
      if(typeof f!=='function') return 'no-put-export';
      /* 复位到 0 并等一帧 */
      f(NM, 0);
      return new Promise(function(res){
        setTimeout(function(){
          const v0=+core.getParameterValueByIndex(ix).toFixed(4);
          window.__s710={nm:NM, v0:v0, tgt:TGT, trace:[], putRet:null};
          const t0=performance.now();
          try{ window.__s710.putRet=String(f(NM, TGT)); }catch(e){ window.__s710.putRet='EXC:'+e.message; }
          const tick=function(){
            const v=+core.getParameterValueByIndex(ix).toFixed(4);
            window.__s710.trace.push([Math.round(performance.now()-t0), v]);
            if(performance.now()-t0 < 1500) requestAnimationFrame(tick);
            else res(JSON.stringify(window.__s710));
          };
          requestAnimationFrame(tick);
        }, 300);
      });
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(PROBE, 60)
    print('\n  put 返回:', str(r)[:120])
    time.sleep(2.0)
    tr = ev("(()=>{try{return JSON.stringify(window.__s710||null);}catch(e){return 'ERR';}})()", 30)
    try:
        d = json.loads(tr)
    except Exception:
        d = {}
    print('  nm=%s  v0=%s  tgt=%s  putRet=%s'
          % (d.get('nm'), d.get('v0'), d.get('tgt'), d.get('putRet')))
    tps = d.get('trace') or []
    print('  轨迹 %d 点:' % len(tps))
    for t, v in tps[:16]:
        print('    +%-5s ms  v=%s' % (t, v))

    if len(tps) >= 2:
        first = tps[0][1]
        tgt = float(d.get('tgt') or 0)
        print('')
        print('  首个采样 +%sms v=%s（target=%s）' % (tps[0][0], first, tgt))
        if abs(float(first) - tgt) < 0.01:
            print('  ⇒ **首帧即到终值 ⇒ 产品无平滑层**')
        else:
            print('  ⇒ 有中间值 ⇒ 产品某处已有平滑')

    # B. 也测 __l2ParamExecRef 的结构（是否已有 target 概念）
    print('\n' + '=' * 96)
    print('  paramExec 对象结构（看是否已有 target / smooth 概念）')
    print('=' * 96)
    print('  ', str(ev("""(()=>{try{
      const p=(typeof window.__l2ParamExecRef==='function')
        ? window.__l2ParamExecRef() : null;
      if(!p) return 'null';
      const ks=Object.keys(p);
      return JSON.stringify({type:typeof p, keys:ks.slice(0,30)});
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:500])

    return 0


if __name__ == '__main__':
    sys.exit(main())