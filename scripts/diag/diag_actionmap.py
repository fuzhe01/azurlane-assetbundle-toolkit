#!/usr/bin/env python3
"""S655 实测 ACTION_MAP 的键与内容：为何 `actionFor(sk.key, 'TouchIdle1')` 返回 null。

## 决定性（S653）
```
actionFor(sk.key,'TouchIdle1') → null
⇒ 要么 ACTION_MAP[sk.key] 不存在，要么 idx['touchidle1'] 不存在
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

    port = 12200
    prof = os.path.join(ROOT, '.diag', 's655_%d' % os.getpid())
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
    print('S655 ACTION_MAP 实测')
    print('=' * 92)

    # ① 通过产品出口查 ACTION_MAP（L7257 有只读出口）
    print('\n[① 产品 ACTION_MAP 只读出口]')
    for nm in ('__l2ActionFor', '__l2ActionMapDump'):
        print('   %-20s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    # ② 直接问 __l2ActionFor 对若干区名的结果
    print('\n[② __l2ActionFor(drawName) 逐区]')
    for nm in ('TouchIdle1', 'TouchIdle7', 'TouchIdle20', 'TouchIdle14',
               'TouchHead', 'TouchDrag15'):
        r = ev("(()=>{try{var f=window.__l2ActionFor;"
               "if(typeof f!=='function') return 'no-export';"
               "return JSON.stringify(f(%s));}catch(e){return 'ERR:'+e.message;}})()"
               % _j.dumps(nm), 25)
        print('   %-16s → %s' % (nm, str(r)[:100]))

    # ③ 数据侧：map.json 里这些 draw 的 kind 与 action
    print('\n[③ map.json 里这些 draw 的行]')
    mp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                     'ship_l2d_map.json'), encoding='utf-8'))
    rows = mp.get(MODEL) or []
    for want in ('touchidle1', 'touchidle7', 'touchidle20', 'touchidle14',
                 'touchhead', 'touchdrag15'):
        hit = [r for r in rows if str(r.get('draw') or '').lower() == want]
        print('   %-14s 行数=%d  %s'
              % (want, len(hit),
                 json.dumps(hit[0], ensure_ascii=False)[:88] if hit else '—'))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())