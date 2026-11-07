#!/usr/bin/env python3
"""S542 按审核的正确分类（「谁写这个参数」）重新分类 4 行 + 查 wuqi_3 moc3 默认值。

## 审核的两处纠正（我核实完全成立）
```
全库 ignore_action 分布: {0: **187**, 1: **2318**}   ← 我说"只有 1 个"错一个数量级
4 行 start_value!=0 的 ignore_action **全是 1**      ← 我说"只有 mingji_2"错
ignoreAction 在 lua 里**只在一处**用（live2ddrag.lua L236，startDrag 内）：
  if slot0.ignoreAction and slot0.l2dIsPlaying then return end
  ⇒ 语义 = 「动作播放期间忽略**用户拖拽**」
  ⇒ **与"动作曲线是否写它"完全无关** ⇒ 我的 S536 分类前提错了
```

## 审核的正确分类（按「谁写这个参数」）
```
① action_trigger.type === 7（DRAG_LISTENER_EVENT）⇒ **组件每帧写** ⇒ 不强求保持
② action_trigger === '' + draw_able_name 非空   ⇒ 纯拖拽型 ⇒ **应保持**
③ kind === 'drag' ⇒ 同上
④ 有 state_sets ⇒ 动作显式写 ⇒ 不强求
```

## 4 行按此分类
```
qiershazhi_2/touch_drag7  at='' + draw='TouchDrag8'  ⇒ ② ⇒ 应保持 1
mingji_2/ParamBox         at='' + draw=''            ⇒ ②（无 draggable）⇒ 应保持 1
gaoxiong_7/Touch_drag9    at={type:7}                ⇒ ① ⇒ 不强求
wuqi_3/touch_drag7        at='' + draw='TouchDrag7'  ⇒ ② ⇒ **应保持 180**
⇒ wuqi_3 的 -180 是**回归**（②类却变了，且符号翻转）
```

## 本脚本：查 wuqi_3 的 moc3 默认值（符号翻转的机械解释）
```
若 dv = **-180** ⇒ S517 的 `sp[i]=d` 把它对齐到 -180 ⇒ **直接解释符号翻转**
⇒ 修法：S517 只应对「不在 _initOvParams 里」的参数对齐 sp[i]
        （在集合里的保留 sp 原值，让 S536 的每帧重申接管）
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

CASES = [
    ('qiershazhi_2', 'touch_drag7', 1, 'type2-drag'),
    ('mingji_2', 'ParamBox', 1, 'type2-nodraw'),
    ('gaoxiong_7', 'Touch_drag9', 2, 'type1-component'),
    ('wuqi_3', 'touch_drag7', 180, 'type2-drag'),
]


def one(model, param, want, cls, port):
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait

    pref = os.path.join(ROOT, '.diag', 's542_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + model],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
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
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'CDP'}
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
                    return 'EXC:' + str(d.get('description') or '')[:140]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=200)
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    READ = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + json.dumps(param) + ");"
            "var sp=c._savedParameters;"
            "return JSON.stringify({v:pi>=0?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
            "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
            "mn:pi>=0?+c.getParameterMinimumValue(pi).toFixed(4):null,"
            "mx:pi>=0?+c.getParameterMaximumValue(pi).toFixed(4):null,"
            "ix:pi,"
            "inInitOv:(window.__l2InitOvParams)?window.__l2InitOvParams.has("
            + json.dumps(param) + "):'noexp'});}catch(e){return 'ERR:'+e;}})()")

    def snap():
        r = ev(READ, 25)
        try:
            return json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    s0 = snap()
    for g in ('touch_idle1', 'touch_drag1', 'idle'):
        ev("(()=>{try{window.__l2play(" + json.dumps(g) + ");}catch(e){}return 1;})()", 25)
        time.sleep(1.8)
    time.sleep(2.0)
    s1 = snap()

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.0)
    return {'cls': cls, 's0': s0, 's1': s1, 'want': want}


def main():
    print('=' * 90)
    print('S542 按「谁写这个参数」重新分类 + 查 moc3 默认值')
    print('=' * 90)
    for i, (model, param, want, cls) in enumerate(CASES):
        r = one(model, param, want, cls, 11540 + i * 2)
        if 'err' in r:
            print('  ❌ %-16s %-14s %s' % (model, param, r['err']))
            continue
        s0, s1 = r['s0'], r['s1']
        print('\n  %-16s %-14s [%s] 期望=%s' % (model, param, cls, want))
        print('     before: v=%-8s saved=%-8s **dv=%-8s** range=[%s,%s] inInitOv=%s'
              % (s0.get('v'), s0.get('saved'), s0.get('dv'),
                 s0.get('mn'), s0.get('mx'), s0.get('inInitOv')))
        print('     after : v=%-8s saved=%-8s'
              % (s1.get('v'), s1.get('saved')))
        dv = s0.get('dv')
        if dv is not None and want is not None and abs(float(dv) - float(want)) > 0.05:
            print('     ⚠️ **moc3 默认值 dv=%s 与 start_value=%s 不同**' % (dv, want))
            if abs(float(dv)) == abs(float(want)):
                print('        ⇒ **符号翻转的直接解释**：S517 的 sp[i]=d 把它对齐到 dv')
        keep = (s1.get('v') is not None and abs(s1['v'] - want) <= 0.05)
        need = cls in ('type2-drag', 'type2-nodraw')
        print('     ⇒ %s' % ('✅ 保持' if keep else '❌ 变了'
                             + ('（**该保持却变了 = 回归**）' if need else '（该类不强求）')))

    print('')
    print('=' * 90)
    return 0


if __name__ == '__main__':
    sys.exit(main())