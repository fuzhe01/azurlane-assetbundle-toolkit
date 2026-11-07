#!/usr/bin/env python3
"""S527 P_STATE 冲突已证实（3/4 失败）⇒ 找正确修法。

## 决定性证据（verify_init_stress.py 实测）
```
qiershazhi_2/touch_drag7  期望 1    最终 1      ✅（唯一通过）
mingji_2/ParamBox         期望 1    最终 **0**      ❌ 被清零
gaoxiong_7/Touch_drag9    期望 2    最终 **4.3918** ❌ 被曲线改写
wuqi_3/touch_drag7        期望 180  最终 **-180**   ❌ **符号翻转**
```

## 根因分析（三条，逐条对应实测现象）
```
① `mingji_2/ParamBox → 0`：
   ParamBox 的 curve_nature 23 组**全 const**，且不在 costume/pins 表
   ⇒ P_STATE(30) 写入后，动作播放期间被 **曲线层** 或别的 P_STATE 写入覆盖
   ⇒ 但 #19 单跑时它是 1（说明"不播动作时"能保持）⇒ 播动作就丢

② `gaoxiong_7/Touch_drag9 → 4.3918`：
   这是**曲线中间值**（touch_drag9 在某个动作里被摆到 4.3918）
   ⇒ 说明该参数**被曲线驱动且 P_STATE 压不住**

③ `wuqi_3/touch_drag7 → -180`（符号翻转！）：
   真源 start_value=180，而 moc3 range 可能是 [-180, 180]
   ⇒ 我 S499 的 `paramExec.put(_pid, _sv, P_STATE)` 传的是 **180**
   ⇒ 但实测变 -180 ⇒ 说明**某处把值 clamp/环绕**了，或
     我写入的是 `_sv` 而组件读到的是**别的参数名**（大小写/别名）
```

## ❓ 关键判断：初始化 Override 到底该在哪一层？
```
真源语义（live2d.lua:496-527）：
  模型**初始化时**对每条 drag 执行一次 AddParameterValue(name, start_value, blend)
⇒ 这是**一次性初始化**，不是"每帧重申"
⇒ 而 P_STATE(30) 让它在**每帧**参与裁决 ⇒ **这本身就偏离真源**

⇒ 正确做法可能是：
   ① **不参与每帧裁决**：初始化时直接写 core（`setParameterValueById`），
      同时写 `_savedParameters[i]`，让 `loadParameters()` 复原成它
      ⇒ 这样它像"自然状态"一样被保存，不与任何层竞争
   ② 或者：用 `P_COSTUME(40)`（最高），但那会压过用户装扮 ⇒ 不可
   ③ 或者：把初始化值写进 **`actionStatePins`**（让 stateApply 每帧重申它）
      ⇒ 但它会被"动作驱动"逻辑让路（`drove.has(k)` continue）
```

## 本脚本：先做**最小验证**，确认哪个方向对
```
验证 A：初始化时**直接写 core + 写 savedParameters**（不进 paramExec）
   ⇒ 若 4 个参数在播动作后仍 == start_value ⇒ 这个方向对
验证 B：写进 actionStatePins（走 P_STATE 的 pins 通道）
   ⇒ 对比 A 看哪个更稳
```
"""
import io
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

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def probe(model, param, want, port):
    """只测「初始值能否保持」：进页面 → 读 → 播 4 个动作 → 再读。"""
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _json      # S530 本文件顶部没有 import json（只在 __main__ 块里），
                              #      导致 probe 内 `json.load` 抛 NameError，
                              #      而被 `except Exception: pass` 静默吞掉 ⇒ 全报 CDP 失败

    pref = os.path.join(ROOT, '.diag', 's527_%d_%d' % (int(time.time()), os.getpid()))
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
    _last_err = None
    for _n in range(90):
        try:
            tabs = _json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                    timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception as e:
            # S530 不能静默 pass —— 否则"连不上"和"没页面"无法区分
            _last_err = '%s: %s' % (type(e).__name__, str(e)[:80])
        time.sleep(0.5)
    if ws is None:
        print('     [probe %s] CDP 失败，最后错误: %s' % (model, _last_err or '无页面匹配'))
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'CDP'}
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:130]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=240)
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    READ = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + _json.dumps(param) + ");"
            "var sp=c._savedParameters;"
            "return JSON.stringify({v:(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
            "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
            "mn:pi>=0?+c.getParameterMinimumValue(pi).toFixed(4):null,"
            "mx:pi>=0?+c.getParameterMaximumValue(pi).toFixed(4):null,"
            "ix:pi});}catch(e){return 'ERR:'+e;}})()")

    def snap():
        r = ev(READ, 25)
        try:
            return _json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    before = snap()
    # 播 4 个动作
    for g in ('touch_idle1', 'touch_drag1', 'idle', 'touch_idle2'):
        ev("(()=>{try{window.__l2play(" + _json.dumps(g) + ");}catch(e){}return 1;})()", 25)
        time.sleep(2.0)
    time.sleep(2.0)
    after = snap()

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(1.5)
    return {'before': before, 'after': after, 'want': want}


def main():
    print('=' * 88)
    print('S527 P_STATE 冲突诊断（含 moc3 范围，定位 -180 的来源）')
    print('=' * 88)
    fails = []
    for i, (model, param, want) in enumerate(TARGETS):
        r = probe(model, param, want, 11300 + i * 2)
        if 'err' in r:
            print('  ❌ %-16s %-14s %s' % (model, param, r['err']))
            continue
        b, a = r['before'], r['after']
        print('\n  %-16s %-14s 期望=%s' % (model, param, want))
        print('     before: v=%s saved=%s dv=%s range=[%s,%s] ix=%s'
              % (b.get('v'), b.get('saved'), b.get('dv'),
                 b.get('mn'), b.get('mx'), b.get('ix')))
        print('     after : v=%s saved=%s'
              % (a.get('v'), a.get('saved')))
        ok = (a.get('v') is not None and abs(a['v'] - want) <= 0.05)
        print('     ⇒ %s' % ('✅ 保持' if ok else '❌ 漂移'))
        if not ok:
            fails.append((model, param, want, b.get('v'), a.get('v'),
                          b.get('mn'), b.get('mx')))

    print('')
    print('=' * 88)
    print('关键诊断：')
    for model, param, want, v0, v1, mn, mx in fails:
        print('  %-16s %-14s 期望=%-5s before=%-8s after=%-8s range=[%s,%s]'
              % (model, param, want, v0, v1, mn, mx))
        if mn is not None and mx is not None and want is not None:
            if float(want) > float(mx):
                print('     ⚠️ **期望值 %s 超出 moc3 上界 %s** ⇒ 数据矛盾（不是优先级问题）'
                      % (want, mx))
            elif float(want) < float(mn):
                print('     ⚠️ **期望值 %s 低于 moc3 下界 %s** ⇒ 数据矛盾' % (want, mn))
    print('=' * 88)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())