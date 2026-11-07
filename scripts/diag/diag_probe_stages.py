#!/usr/bin/env python3
"""S529 定位 probe 为何 CDP 失败：逐阶段打印。

## 已确认
```
diag_cdp_fail.py 里：launch → sleep 3 → urlopen('/json') **第1次就通**（tabs=8, gallery=1）
diag_pstate_conflict.probe：同样 launch → 轮询 json(90×0.5s) → **返回 CDP**
⇒ 差别在 probe 的轮询**在 try 里做了 websocket.create_connection**
⇒ 若 create_connection 抛异常，会被 except 吞掉 ⇒ 看不到真因
```

## 本脚本：把每一步的错误都打印出来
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P

    port = 11460
    pref = os.path.join(ROOT, '.diag', 's529_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    print('=' * 80)
    print('S529 probe 逐阶段诊断（port=%d）' % port)
    print('=' * 80)

    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=mingji_2'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('[launch] pid=%d' % proc.pid)

    print('\n[① 轮询 /json 并尝试 create_connection —— 打印每次的真实异常]')
    ok_ws = None
    for attempt in range(40):
        time.sleep(0.5)
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                    timeout=5))
        except Exception as e:
            if attempt % 6 == 0:
                print('  #%d urlopen 失败: %s: %s' % (attempt + 1, type(e).__name__, str(e)[:70]))
            continue
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
        if not tt:
            if attempt % 6 == 0:
                print('  #%d tabs=%d 但无 gallery 页（urls=%s）'
                      % (attempt + 1, len(tabs),
                         [x.get('url', '')[:40] for x in tabs[:3]]))
            continue
        try:
            ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
            ok_ws = ws
            print('  #%d ✅ create_connection 成功' % (attempt + 1))
            break
        except Exception as e:
            print('  #%d ❌ create_connection 失败: %s: %s'
                  % (attempt + 1, type(e).__name__, str(e)[:90]))
            continue

    if ok_ws is None:
        print('  ❌ 20s 内未连上')
        CT.kill_tree(proc.pid, profile=pref)
        time.sleep(1)
        CT._purge_all_diag()
        return 1

    # ② 测一次 Runtime.evaluate
    print('\n[② Runtime.evaluate 冒烟]')
    mid = [0]

    def ev(expr, t=60):
        mid[0] += 1
        ok_ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                               'params': {'expression': expr, 'returnByValue': True,
                                          'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ok_ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    print('  1+1 = %s' % ev('1+1', 20))
    print('  readyState = %s' % ev('document.readyState', 20))
    print('  __l2CoreRef = %s' % ev("typeof window.__l2CoreRef", 20))

    # ③ 等模型
    print('\n[③ 等模型就绪]')
    for k in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            print('   ✅ 第%d次就绪' % (k + 1))
            break
    else:
        print('   ❌ 80s 未就绪')

    ok_ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.5)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())