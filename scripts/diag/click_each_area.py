#!/usr/bin/env python3
"""S639 实测：ougen_8 每个判定区点击后**实际播放的死**组，与真源 `action` 对比。

## 为什么必须实测（数据层已证明正确）
```
S638：map 的 28 条 draw→action 与真源 **完全一致**（0 不一致）
⇒ 数据对了 ⇒ 问题在**执行链**：点击 → fireTrigger/onUp → play()
⇒ 必须逐区点击、读 currentGroup，与真源 action 对比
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
SID = '403037'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    # 真源期望
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                        encoding='utf-8'))
    want = {}
    for k, v in raw.items():
        if not isinstance(v, dict) or str(v.get('ship_skin_id')) != SID:
            continue
        at = v.get('action_trigger')
        if not (isinstance(at, dict) and at.get('type') == 2):
            continue
        act = at.get('action')
        draw = str(v.get('draw_able_name') or '')
        if act and draw:
            want[draw.lower()] = str(act)
    print('真源期望 %d 条' % len(want))

    port = 12040
    prof = os.path.join(ROOT, '.diag', 's639_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1280,900',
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

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
           "var st=(mgr&&mgr.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")

    print('')
    print('=' * 94)
    print('S639 逐区点击 → 实际播放组 vs 真源期望')
    print('=' * 94)

    res = []
    for draw, exp in sorted(want.items()):
        # 回 idle
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.9)
        # 用产品自己的 fireTrigger（点击区名的入口）
        r = ev("(()=>{try{var f=window.__l2FireTrigger;"
               "if(typeof f!=='function') return 'no-export';"
               "return String(f(" + _j.dumps(draw) + "));}"
               "catch(e){return 'ERR:'+e.message;}})()", 25)
        time.sleep(1.1)
        got = ev(GRP, 20)
        res.append((draw, exp, got, r))

    bad = [x for x in res if str(x[1]).lower() != str(x[2]).lower()]
    print('  对比 %d 个区：一致 %d，**不一致 %d**'
          % (len(res), len(res) - len(bad), len(bad)))
    print('')
    if bad:
        print('  === 不一致（点击后播错 / 没播）===')
        for draw, exp, got, r in bad:
            print('    %-16s 真源=%-14s 实际=%-14r fireTrigger=%r'
                  % (draw, exp, got, r))
    print('')
    print('  === 一致的（前 12）===')
    for draw, exp, got, r in res:
        if str(exp).lower() == str(got).lower():
            print('    %-16s → %s' % (draw, exp))
            if len([1 for x in res if str(x[1]).lower() == str(x[2]).lower()]) > 12:
                break
    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())