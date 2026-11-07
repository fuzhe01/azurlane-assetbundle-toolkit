#!/usr/bin/env python3
"""S562 查 `_applyListenerChange` 在 eval 场景下为何没生效（读诊断口）。

## 矛盾现象
```
定点探针（probe_neg_delta_groups）：change **生效**（beilaosenlin_2 touch_drag3 → 1 ✅）
eval（e_state30b）：结果**完全没变**（81.0%，同 3 条 FAIL）

⇒ 两者差别：
  · 定点探针：window.__l2play('touch_drag3') 手动调
  · eval：ob.play(gtrig) —— 可能走**另一个**入口
⇒ 必须读 `__l2ChangeN` / `__l2ChangeDbg` 看 apply 到底跑没跑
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
MODEL = 'beilaosenlin_2'
PARAM = 'dxbz4'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11620
    pref = os.path.join(ROOT, '.diag', 's562_%d' % os.getpid())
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    print('\n[① 出口存在性]')
    print('  __l2ApplyListenerChange:', ev("typeof window.__l2ApplyListenerChange", 20))
    print('  __l2ChangeN (初值):', ev("(window.__l2ChangeN||0)", 20))

    print('\n[② 直接调出口，看返回]')
    print('  apply("touch_drag3") =>', ev(
        "(()=>{try{var f=window.__l2ApplyListenerChange;"
        "return f? f('touch_drag3'): 'no-export';}catch(e){return 'ERR:'+e;}})()", 30))
    print('  __l2ChangeDbg:', ev("(()=>{try{return JSON.stringify(window.__l2ChangeDbg||null);}catch(e){return 'ERR';}})()", 25))

    print('\n[③ 走产品 play 入口]')
    print('  __l2play("touch_drag3") =>', ev(
        "(()=>{try{window.__l2play('touch_drag3');return 'called';}catch(e){return 'ERR:'+e;}})()", 30))
    time.sleep(3.0)
    print('  __l2ChangeN (after play):', ev("(window.__l2ChangeN||0)", 20))
    print('  __l2ChangeDbg:', ev("(()=>{try{return JSON.stringify(window.__l2ChangeDbg||null);}catch(e){return 'ERR';}})()", 25))
    print('  参数 v:', ev("(()=>{try{var c=window.__l2CoreRef();"
           "var pi=c.getParameterIndex(" + _j.dumps(PARAM) + ");"
           "return pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null;}catch(e){return null;}})()", 20))

    print('\n[④ 查 rows 是否有 listener_data]')
    print('  rows 里 dxbz4 的 listener_data:', ev(
        "(()=>{try{var rs=(typeof window.__l2Rows==='function')?window.__l2Rows():"
        "((typeof KEY2ROWS_CACHE!=='undefined')?KEY2ROWS_CACHE[(window.__l2SkinKey&&window.__l2SkinKey())||'']:null);"
        "if(!rs) return 'no-rows';"
        "var h=rs.filter(function(r){return String(r.param)===" + _j.dumps(PARAM) + ";});"
        "return JSON.stringify(h.slice(0,2));}catch(e){return 'ERR:'+e;}})()", 30))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())