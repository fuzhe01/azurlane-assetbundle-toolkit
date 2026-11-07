#!/usr/bin/env python3
"""S653 验证 S651 的跨区抢占修复是否生效（读诊断）。

## 现象（S652，坐标已新鲜）
```
TouchHead      → touch_head  ✅ 正常播动作
TouchBody/Special/Drag11/15/16/17 → idle    （真源无 action，符合预期）
TouchIdle1     → idle  ❌ 期望 touch_idle1
TouchIdle14    → idle  ❌ 期望 touch_idle14
TouchIdle20    → idle  ❌ 期望 touch_idle20
TouchIdle7     → idle  ❌ 期望 touch_idle8
⇒ 4 个有 action 的区仍没播 ⇒ S651 的 `cb=null` 分支没生效，或生效后仍走装扮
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

    port = 12180
    prof = os.path.join(ROOT, '.diag', 's653_%d' % os.getpid())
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
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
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

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('')
    print('=' * 92)
    print('S653 S651 修复是否生效')
    print('=' * 92)

    # ① 关键依赖：actionFor 是否存在（S651 用它判本区有无 action）
    print('\n[① S651 依赖的出口]')
    for nm in ('actionFor', '__l2ActionFor'):
        print('   %-18s %s' % (nm, ev("typeof %s" % nm if nm == 'actionFor'
                                      else "typeof window[%s]" % _j.dumps(nm), 20)))

    # ② 对 TouchIdle1：看 actionFor 能否拿到 action
    print('\n[② actionFor(sk.key, "TouchIdle1") 能否拿到 action]')
    print('   ', ev("""(()=>{try{
      if(typeof actionFor!=='function') return 'no-actionFor';
      var r=actionFor((window.__l2SkinKey?window.__l2SkinKey():'')||'', 'TouchIdle1');
      return JSON.stringify(r);
    }catch(e){return 'ERR:'+e.message;}})()""", 25))

    # ③ 直接问：K2R 里 TouchIdle1 那行的 param 是什么（S651 最后那条判据用它）
    print('\n[③ KEY2ROWS_CACHE 里 TouchIdle1 的行]')
    print('   ', ev("""(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0];
      const sk=(window.__l2SkinKey&&window.__l2SkinKey())||'';
      const rs=(window.KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk])||[];
      const hit=rs.filter(function(r){return String(r.draw||'').toLowerCase()==='touchidle1';});
      return JSON.stringify({sk:sk, n:rs.length, rows:hit.slice(0,3)});
    }catch(e){return 'ERR:'+e.message;}})()""", 30))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())