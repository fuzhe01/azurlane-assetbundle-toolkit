#!/usr/bin/env python3
"""S535 修正 P_STATE 冲突判据：**按「动作是否驱动该参数」分类**，不是一刀切。

## 我的判据错在哪（决定性证据）
```
diag_naming_check.py 读出的真源行：
  mingji_2/ParamBox    : ignore_action:true, limit_time:1
       ⇒ **动作不该动它** ⇒ 播动作后变 0 是**真问题**
  gaoxiong_7/Touch_drag9: state_sets:{TouchDrag9:1,TouchDrag10:2,...}, state_type:2
       ⇒ **动作会写它**（actionStatePins 通道）⇒ 播动作后变 1 是**真源正确行为**
  wuqi_3/touch_drag7   : kind:"drag", range:[-180,180], offset_y:-2
       ⇒ **拖拽轴驱动** ⇒ 播动作后被拖到 -180 是**正常**
```

**⇒ 我原来的判据「播完所有动作后仍 == start_value」是错的：
   它要求「动作驱动过的参数也不许变」，而真源语义是
   「初始化时设一次，之后**动作可以改**」（这正是 start_value 的意义）。**

## 正确判据（三条，按类分）
```
① ignore_action:true 的参数 ⇒ 播任何动作后**必须** == start_value  （真问题才红）
② state_sets 管的参数 ⇒ 动作期间允许变，但**回待机后**应回到 idle 组曲线值
③ drag 类参数 ⇒ 允许被拖动，但**不播动作 / 不动鼠标**时应 == start_value
```

## 本脚本：只测 ①（唯一有判别力的那条）
```
mingji_2/ParamBox 是唯一 ignore_action:true 且 start_value!=0 的样本
⇒ 判据：进页面 → 读 v（应 1）→ 播 4 个动作 → 读 v（**仍应 1**）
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

# 只挑 ignore_action:true 且有非零 start_value 的样本（离线筛出来）
TARGET = ('mingji_2', 'ParamBox', 1)


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait

    model, param, want = TARGET
    print('=' * 84)
    print('S535 P_STATE 冲突**正确判据**：只测 ignore_action 参数')
    print('=' * 84)
    print('  样本: %s / %s  期望保持 %s' % (model, param, want))
    print('  依据: 该行 ignore_action:true ⇒ 动作不该动它')

    pref = os.path.join(ROOT, '.diag', 's535_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=11520', '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + model],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:11520/json',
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
        print('FAIL: CDP')
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=200)
    if not ok:
        print('not-ready')
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    READ = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + json.dumps(param) + ");"
            "var sp=c._savedParameters;"
            "var m=window.__l2ModelRef();"
            "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
            "var st=(mgr&&mgr.state)||{};"
            "return JSON.stringify({v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
            "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
            "g:String(st.currentGroup||''),"
            "wdvErr:window.__l2WdvErr||'none',"
            "inInitOv:(window.__l2InitOvParams&&window.__l2InitOvParams.has)"
            "?window.__l2InitOvParams.has(" + json.dumps(param) + "):'no-export'});}"
            "catch(e){return 'ERR:'+e;}})()")

    def snap(tag):
        r = ev(READ, 25)
        d = {}
        try:
            d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            pass
        print('  %-22s v=%-8s saved=%-8s dv=%-6s g=%-10s inInitOv=%s'
              % (tag, d.get('v'), d.get('saved'), d.get('dv'), d.get('g'),
                 d.get('inInitOv')))
        return d

    print('')
    s0 = snap('① 初始')
    ok1 = (s0.get('v') is not None and abs(s0['v'] - want) <= 0.05)
    print('     ⇒ 初始 == %s : %s' % (want, '✅' if ok1 else '❌'))

    print('\n② 播 4 个动作（含 idle 回落）')
    trace = []
    for g in ('touch_idle1', 'touch_drag1', 'touch_idle2', 'idle'):
        ev("(()=>{try{window.__l2play(" + json.dumps(g) + ");}catch(e){}return 1;})()", 25)
        time.sleep(2.2)
        d = snap('   after ' + g)
        trace.append((g, d.get('v')))

    time.sleep(2.5)
    s1 = snap('③ 最终')
    ok2 = (s1.get('v') is not None and abs(s1['v'] - want) <= 0.05)
    print('')
    print('=' * 84)
    print('  轨迹: %s' % trace)
    print('  ① 初始 == %s      : %s' % (want, '✅' if ok1 else '❌'))
    print('  ② 播动作后 == %s  : %s' % (want, '✅' if ok2 else '❌'))
    print('  wdvErr: %s' % s1.get('wdvErr'))
    print('  inInitOv: %s' % s1.get('inInitOv'))
    print('')
    allok = ok1 and ok2
    if allok:
        print('⇒ ✅ ignore_action 参数在播动作后**正确保持** ⇒ P_STATE 无冲突')
    else:
        print('⇒ ❌ ignore_action 参数被动作改变 ⇒ **真回归**（P_STATE 需重新设计）')
    print('=' * 84)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.2)
    CT._purge_all_diag()
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())