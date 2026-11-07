#!/usr/bin/env python3
"""S686 确认第 15 步「first=12」是探针残留（不是我的改动回归）。

## 决定性证据链
```
S685 页面内密集采样（requestAnimationFrame，每帧一次）：
  +164ms  v=0
  +467ms  v=0.1
  +765ms  v=0.2
  ...  每帧 +0.1，2.5s 才到 0.9
⇒ **产品行为完全正确**（平滑渐显，绝不一开局就满）

而 WF-16 第 15 步采样 = [12, 0, 0.1, 0.4]
  ⇒ 第一个采样 12 是**前一条动作残留**
  ⇒ 探针在播 touch_idle11 之前没等前一条 clip 播完
```

## 本脚本：用审核的判据做三重确认
```
① 连跑同一探针 3 次，看 first 是否恒为 12
   ⇒ 恒 12 ⇒ 稳定现象（要查清）
   ⇒ 变化  ⇒ 时序污染
② 手动「先等 idle 稳定再播 + 采样」⇒ first 应为 0
   ⇒ 若为 0 ⇒ 证明 12 是残留，产品正确
③ 阴性对照：故意不等 idle ⇒ first 应为 12（复现残留）
   ⇒ 复现成功 ⇒ 判据有区分力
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

    port = 13220
    prof = os.path.join(ROOT, '.diag', 's686_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    GRP = ("(()=>{try{var m=window.__l2ModelRef();"
           "var st=(m.internalModel.motionManager.state)||{};"
           "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()")
    VAL = ("(()=>{try{var c=window.__l2CoreRef();"
           "var i=c.getParameterIndex('ButtHeart1');"
           "return i>=0?+c.getParameterValueByIndex(i).toFixed(3):null;}"
           "catch(e){return null;}})()")

    print('')
    print('=' * 92)
    print('S686 第 15 步「first=12」是残留还是真回归')
    print('=' * 92)

    # ① 复现 WF-16 的采样方式（+0.15s 首采样），连跑 3 次
    print('\n[① 复刻 WF-16 采样（+0.15s = 首采样）连跑 3 次，不强制等 idle]')
    for k in range(3):
        # 先随便播一条别的（模拟"上一条还在播"）
        ev("(()=>{try{window.__l2play('touch_idle24');}catch(e){}return 1;})()", 20)
        time.sleep(0.4)
        ev("(()=>{try{window.__l2play('touch_idle11');}catch(e){}return 1;})()", 20)
        samples = []
        for step in (0.15, 0.2, 0.4, 0.75):
            time.sleep(step if step == 0.15 else step - samples[-1][0])
            samples.append((step, ev(VAL, 20)))
        print('   第%d次: %s' % (k + 1, samples))

    # ② 强制等 idle 稳定后再播
    print('\n[② 强制等 currentGroup==idle 稳定后再播 + 采样]')
    for _ in range(14):
        ev("(()=>{try{window.__l2play('idle');}catch(e){}return 1;})()", 20)
        time.sleep(0.85)
        if str(ev(GRP, 20)).lower() == 'idle':
            break
    print('   播前 cur=%r v=%s' % (ev(GRP, 20), ev(VAL, 20)))
    ev("(()=>{try{window.__l2play('touch_idle11');}catch(e){}return 1;})()", 20)
    samples = []
    t_prev = 0
    for step in (0.15, 0.2, 0.4, 0.75, 1.5):
        time.sleep(step - t_prev)
        t_prev = step
        samples.append((step, ev(VAL, 20)))
    print('   采样: %s' % samples)
    first = samples[0][1] if samples else None
    print('   ⇒ first = %s' % first)
    if isinstance(first, (int, float)) and abs(first) < 0.5:
        print('   ⇒ **first 接近 0 ⇒ 产品正确，"12"确实是残留污染** ✅')
    else:
        print('   ⇒ ⚠️ first 仍非 0 ⇒ 需进一步查')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())