#!/usr/bin/env python3
"""S632 定位 WF-16 第 12 步：`currentGroup=''` 是「没在播」还是「切组失败」。

## 决定性现象（wf16_final.txt）
```
✅ 该模型必须有 main_3（回退目标存在）
✅ 该模型确实缺至少一个 main_N
✅ 回退必须留痕到 __l2MainFallback
      {"fallback": [["main_5","main_3",9916.39999999851]]}   ← **回退确实发生了**
✅ 数据缺口必须留痕到 __l2MissingGroup {"missing":["main_5"]}
❌ 实际播放组必须是 main_3（实际 ''）
❌ currentGroup 不许为空（说明确实切了组）
⇒ **回退留痕在，但 currentGroup 读到空串**
⇒ 两种可能：
   A. main_3 播完之后 state.complete() 把 currentGroup 清成 undefined（时序问题）
   B. 真的没切组
```

## 判据
```
播放后**立刻**（0~100ms）采样 currentGroup：
  非空 ⇒ 时序问题（读太晚）
  空   ⇒ 真没切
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
MODEL = 'suweiaitongmeng_3'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 11980
    pref = os.path.join(ROOT, '.diag', 's632_%d' % os.getpid())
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

    G = ("(()=>{try{var m=window.__l2ModelRef();"
         "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
         "var st=(mgr&&mgr.state)||{};"
         "return JSON.stringify({cur:String(st.currentGroup||''),"
         "prio:(st.currentPriority!==undefined?st.currentPriority:null)});}"
         "catch(e){return 'ERR';}})()")

    def g():
        r = ev(G, 20)
        try:
            return json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    print('')
    print('=' * 86)
    print('S632 %s：播 main_5（不存在），看回退与 currentGroup 时序' % MODEL)
    print('=' * 86)
    print('  前置:', ev("(()=>{try{var d=(window.__l2ModelRef().internalModel"
           ".motionManager.definitions)||{};"
           "return JSON.stringify({hasMain3:!!d['main_3'],hasMain5:!!d['main_5'],"
           "keys:Object.keys(d).filter(function(k){return k.indexOf('main')===0;}).length});}"
           "catch(e){return 'ERR';}})()", 25))

    print('\n  [播放前] %s' % g())
    print('  play(main_5):', ev("(()=>{try{return String(window.__l2play('main_5'));}"
                               "catch(e){return 'ERR';}})()", 25))
    print('\n  逐 100ms 采样 12 次:')
    for k in range(12):
        time.sleep(0.1)
        d = g()
        print('    +%.1fs cur=%-12r prio=%s' % ((k + 1) * 0.1, d.get('cur'), d.get('prio')))

    print('\n  fallback 痕迹:', ev("(()=>{try{return JSON.stringify("
           "window.__l2MainFallback||null);}catch(e){return 'ERR';}})()", 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    CT._purge_all_diag()
    return 0


if __name__ == '__main__':
    sys.exit(main())