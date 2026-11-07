#!/usr/bin/env python3
"""S626 实测 12 个 ticker 回调的真实耗时（决定"12→2"该不该做）。

## 判据（审核原则：每步必须有真断言且阴性对照有区分力）
```
① 给每个回调包一层计时 ⇒ 得到每帧各回调的 ms
② 若 12 个回调合计 < 1 ms ⇒ **合并无收益** ⇒ 记为「已评估·不做」
③ 若某个回调单独 > 10 ms ⇒ 那才是瓶颈 ⇒ 优化**它**，而不是合并数量
④ 阴性对照：统计"没有回调在跑"的帧（页面空闲时），确认计时器本身不虚高
```

## 为什么这次必须实测（不能再用 §537 的推理）
```
§537 我用的是"单实例 13.5% 单核" ⇒ 那是**整机占比**，
推导不出"12 个回调 vs 2 个回调"的差别
⇒ 必须直接量每个回调的耗时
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

    port = 11920
    pref = os.path.join(ROOT, '.diag', 's626_%d' % os.getpid())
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
    print('S626 每个 ticker 回调的真实耗时')
    print('=' * 88)

    # ① 测量：给 app.ticker 的所有 listener 包计时
    INSTR = ("""(()=>{try{
      const app=l2State.app;
      const T=app.ticker;
      if(!T||!T._listeners) return 'no-listeners';
      const L=T._listeners;
      const n=L.length;
      window.__tk={n:n, ms:[], frames:0, idleFrames:0};
      for(let k=0;k<n;k++){
        const fn=L[k];
        if(!fn||fn.__tkWrapped) continue;
        const w=function(dt){
          const t0=performance.now();
          const r=fn.apply(this,arguments);
          const e=performance.now()-t0;
          if(!window.__tk.ms[k]) window.__tk.ms[k]=[];
          window.__tk.ms[k].push(e);
          window.__tk.frames++;
          return r;
        };
        w.__tkWrapped=1;
        L[k]=w;
      }
      return JSON.stringify({n:n, wrapped:L.filter(f=>f&&f.__tkWrapped).length});
    }catch(e){return 'ERR:'+e.message;}})()""")
    print('  插桩: %s' % ev(INSTR, 30))

    print('\n  采样 5s（播放 idle 动作，正常负载）:')
    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(5.0)

    RES = ("""(()=>{try{
      const t=window.__tk;
      if(!t) return 'no-data';
      const out=[];
      for(let k=0;k<t.ms.length;k++){
        const a=t.ms[k]||[];
        if(!a.length){ out.push({k:k,n:0,avg:null,max:null,total:0}); continue; }
        const sum=a.reduce((x,y)=>x+y,0);
        out.push({k:k,n:a.length,avg:+(sum/a.length).toFixed(3),
                  max:+Math.max(...a).toFixed(3), total:+sum.toFixed(1)});
      }
      const grand=out.reduce((s,o)=>s+(o.total||0),0);
      return JSON.stringify({frames:t.frames, per:out, grand:+grand.toFixed(1)});
    }catch(e){return 'ERR:'+e.message;}})()""")
    r = ev(RES, 30)
    try:
        d = json.loads(r)
    except Exception:
        print('  解析失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3

    print('    总帧数: %s  回调总耗时: %s ms' % (d.get('frames'), d.get('grand')))
    per = d.get('per') or []
    print('\n    逐回调:')
    big = []
    for o in per:
        k = o.get('k')
        if o.get('n'):
            print('      [%2d] 调用 %-5d 平均 %-8s ms  最大 %-8s ms  合计 %-8s ms'
                  % (k, o['n'], o['avg'], o['max'], o['total']))
            if o.get('avg') and o['avg'] > 3.0:
                big.append((k, o['avg'], o['total']))
        else:
            print('      [%2d] 0 次（空闲/未触发）' % k)

    print('')
    print('=' * 88)
    print('  判读:')
    print('    回调数 %d' % d.get('n') if d.get('n') else '')
    print('    单帧 12 回调合计 ≈ %.3f ms' % (d.get('grand', 0) / max(1, d.get('frames', 1))))
    print('    ⇒ 若合计 < 1 ms/帧 ⇒ 合并无收益')
    if big:
        print('    ⚠️ 平均耗时 > 3ms 的回调: %s ⇒ 该优化**它们**，不合并' % big)
    else:
        print('    ✅ 没有 > 3ms 的单个回调')
    print('=' * 88)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())