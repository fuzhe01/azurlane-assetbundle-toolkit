#!/usr/bin/env python3
"""S628 用 `_head` 链表遍历 PIXI v6 的 TickerListener，逐个计时。

## 已确认（S627）
```
PIXI **6.5.2**，`app.ticker` 是独立实例（非 shared）
内部字段：_requestId / _maxElapsedMS / _minElapsedMS / _protected / _lastFrame / _head / _tick
⇒ `_listeners` 不存在；**`_head` 是 TickerListener 链表头**
⇒ 每个节点有 `.fn`（回调）、`.context`、`.next`、`.priority`
整帧 `ticker.update` 实测 avg **8.206 ms** / max 10.8（16 帧）
```

## 本脚本
```
遍历 `_head` 链表 ⇒ 找到所有 `.fn` ⇒ 逐个包计时
⇒ 得出「调度开销 = 整帧 - 各回调之和」
   ⇒ 若调度开销 < 1 ms ⇒ **合并无收益**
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

    port = 11960
    pref = os.path.join(ROOT, '.diag', 's628_%d' % os.getpid())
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
    print('=' * 90)
    print('S628 用 `_head` 链表遍历，逐个回调计时')
    print('=' * 90)

    INSTR = """(()=>{try{
      const T=l2State.app.ticker;
      let node=T._head, idx=0, n=0;
      window.__tk2={items:[]};
      while(node){
        if(node.fn){
          const orig=node.fn;
          const k=idx;
          if(!orig.__tk2Wrapped){
            const w=function(dt){
              const t0=performance.now();
              const r=orig.apply(this,arguments);
              const e=performance.now()-t0;
              const it=window.__tk2.items[k];
              if(it){ it.sum+=e; it.n+=1; if(e>it.max) it.max=e; }
              return r;
            };
            w.__tk2Wrapped=1;
            node.fn=w;
          }
          window.__tk2.items.push({idx:k, sum:0, n:0, max:0,
                                   name:(orig.name||'anon').slice(0,28),
                                   prio:(node.priority!==undefined?node.priority:null)});
          n++; idx++;
        }
        node=node.next;
      }
      /* 同时统计整帧 */
      if(!T.__tk2FrameHooked){
        const origUpd=T.update.bind(T);
        window.__tk2.total=0; window.__tk2.frames=0;
        T.update=function(dt){
          const t0=performance.now();
          const r=origUpd(dt);
          const e=performance.now()-t0;
          window.__tk2.total+=e; window.__tk2.frames+=1;
          return r;
        };
        T.__tk2FrameHooked=1;
      }
      return JSON.stringify({listeners:n});
    }catch(e){return 'ERR:'+e.message;}})()"""
    print('  插桩: %s' % ev(INSTR, 30))

    ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 25)
    time.sleep(6.0)

    RES = """(()=>{try{
      const t=window.__tk2;
      if(!t) return 'no-data';
      const items=t.items.map(function(o){
        return {i:o.idx, n:o.n, avg:(o.n?+(o.sum/o.n).toFixed(3):null),
                max:+o.max.toFixed(3), sum:+o.sum.toFixed(1),
                name:o.name, prio:o.prio};
      });
      const cbSum=items.reduce(function(s,o){return s+(o.sum||0);},0);
      return JSON.stringify({frames:t.frames,
        frameAvg:(t.frames?+(t.total/t.frames).toFixed(3):null),
        cbSum:+cbSum.toFixed(1), items:items});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(RES, 30)
    try:
        d = json.loads(r)
    except Exception:
        print('  解析失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3

    fr = d.get('frames') or 0
    favg = d.get('frameAvg')
    items = d.get('items') or []
    print('  帧数 %s  整帧平均 %s ms' % (fr, favg))
    print('')
    print('  逐回调（按 sum 降序）:')
    for o in sorted(items, key=lambda x: -(x.get('sum') or 0)):
        if o.get('n'):
            print('    [%2d] %-28s prio=%-5s 调用 %-5d 平均 %-8s 最大 %-8s 合计 %-9s'
                  % (o['i'], o['name'][:28], o['prio'], o['n'], o['avg'],
                     o['max'], o['sum']))
        else:
            print('    [%2d] %-28s prio=%-5s 0 次' % (o['i'], o['name'][:28], o['prio']))

    cb_avg = (d.get('cbSum') or 0) / max(1, fr)
    print('')
    print('=' * 90)
    print('  各回调合计（平均每帧）: %.3f ms' % cb_avg)
    if favg:
        print('  整帧 ticker.update 平均: %.3f ms' % favg)
        print('  ⇒ 调度开销 = 整帧 - 回调合计 = **%.3f ms**' % (favg - cb_avg))
        if favg - cb_avg < 1.0:
            print('  ⇒ **调度开销 < 1 ms ⇒ 合并「12→2」无收益** ⇒ 应记「已评估·不做」')
        else:
            print('  ⇒ 调度开销 >= 1 ms ⇒ 合并有收益，值得做')
    print('=' * 90)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())