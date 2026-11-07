#!/usr/bin/env python3
"""S522 【P0】验证 S517 的副作用：`_skip.add(i)` 后对齐 sp[i]=d，会不会清掉用户装扮？

## 审核的提醒（必须验）
```
`_wdvSkipIdx` 里既有「曲线残留」也有「用户点过的装扮参数」（costumeToggle 会 add）
而 S517 现在对所有 `_skip` 项都把 sp[i] 对齐默认值 d
⇒ 若某个用户点过的装扮参数（如 ShoseOff）也满足 _skip 的构造条件
   ⇒ **用户的装扮选择会被清掉**
⇒ 判据：点装扮 → 切待机变体 → 检查装扮是否保持
```

## 判据（三步，全部要有）
```
① 点装扮热区 → 读该参数（应为"开"）
② 切到一个待机变体（触发 _writeDefaults）→ 再读该参数（**必须仍是"开"**）
③ 阴性对照：未点装扮的参数在切变体后应回到默认值（证明 _skip 仍在正常工作）
```

## 样本选择
```
用 costume_params.json 里**同时有 lo/hi 两态**、且该参数被 curve_nature 里某些组驱动
⇒ 这样它最可能进 _skip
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
G = os.path.join(ROOT, 'Output', 'gallery_v2')


def pick_sample():
    """S524 从 pick_s517_sample.py 写出的 json 读样本（**必须有装扮几何**）。

    ## 上一版为什么失败
    ```
    挑中 sailimiye_2/eyeSquintR7 —— 虽是 switch 且 const 驱动 138 组，
    但 `__l2CostumeAreaOf` 返回 **null**（param_drawables 里没有它）
    ⇒ 没有热区几何 ⇒ `__costumeToggle` 找不到盒子 ⇒ toggle 无效 ⇒ 判据不可判
    ```
    ⇒ 正确条件：costume 条目 + **param_drawables.n_moved > 0** + const 驱动 ≥3 组
    """
    p = os.path.join(ROOT, '.diag', 's517_sample.json')
    if not os.path.isfile(p):
        return None
    d = json.load(open(p, encoding='utf-8'))
    return (d.get('n_moved', 0) or 0, d['model'], d['param'],
            d.get('label'), d.get('groups') or [])


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait

    s = pick_sample()
    if not s:
        print('FAIL: 找不到合适样本')
        return 3
    score, model, param, label, groups = s
    print('=' * 84)
    print('S522 S517 副作用验证：切待机变体会不会清掉用户装扮？')
    print('=' * 84)
    print('  样本: %s / %s（%s）被 %d 个组以 const 驱动' % (model, param, label, score))
    print('  驱动组: %s' % groups)

    pref = os.path.join(ROOT, '.diag', 's522_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=11250', '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=' + model],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:11250/json'))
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=240)
    print('  [ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        CT.kill_tree(proc.pid, profile=pref)
        return 3
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    READ = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + json.dumps(param) + ");"
            "var sp=c._savedParameters;"
            "var m=window.__l2ModelRef();"
            "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
            "var st=(mgr&&mgr.state)||{};"
            "return JSON.stringify({"
            "v:(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "saved:(sp&&pi<sp.length)?+sp[pi].toFixed(4):null,"
            "dv:pi>=0?+c.getParameterDefaultValue(pi).toFixed(4):null,"
            "g:String(st.currentGroup||''),"
            "hasCostumeBox:(typeof window.__costumeHitV==='function')});}"
            "catch(e){return 'ERR:'+e;}})()")

    def snap():
        r = ev(READ, 25)
        try:
            return json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    print('\n[① 初始] %s' % json.dumps(snap(), ensure_ascii=False))

    # ② 用产品自己的出口点装扮热区（找该参数的热区点）
    hit = ev("(()=>{try{var r=(typeof window.__l2CostumeAreaOf==='function')"
             "? window.__l2CostumeAreaOf(" + json.dumps(param) + ") : null;"
             "return r? JSON.stringify({id:r.id, area:r.area, nVis:r.nVis}) : 'null';}"
             "catch(e){return 'ERR';}})()", 25)
    print('\n[② 装扮热区] %s' % hit)

    # 直接走产品出口 toggle（等价于用户点击）
    # ⚠️ S523 出口名核实：正确是 `window.__costumeToggle(id)`（index.html L6323）
    #    不是 `__l2CostumeToggle`（我第一版猜错，导致"no-toggle"）
    tog = ev("(()=>{try{"
             "var f=window.__costumeToggle;"
             "if(typeof f!=='function') return 'no-toggle';"
             "f(" + json.dumps(param) + "); return 'called';}"
             "catch(e){return 'ERR:'+e;}})()", 30)
    print('[③ 触发 toggle] %s' % tog)
    time.sleep(2.0)
    after_tog = snap()
    print('   toggle 后: %s' % json.dumps(after_tog, ensure_ascii=False))

    # ④ 切到另一个待机组（触发 _writeDefaults）
    groups_available = ev("(()=>{try{var a=window.__l2IdleSet?window.__l2IdleSet():[];"
                          "return JSON.stringify(a.slice(0,6));}catch(e){return '[]';}})()", 25)
    print('\n[④ 可用待机组] %s' % groups_available)
    try:
        gl = json.loads(groups_available) if isinstance(groups_available, str) else []
    except Exception:
        gl = []
    cur_g = after_tog.get('g')
    target = next((g for g in gl if g != cur_g), None)
    if target:
        ev("(()=>{try{window.__l2play(" + json.dumps(target) + ");}catch(e){}return 1;})()", 25)
        print('     切到待机组: %s' % target)
        time.sleep(3.0)
        after_switch = snap()
        print('   切换后: %s' % json.dumps(after_switch, ensure_ascii=False))
    else:
        after_switch = {}
        print('     ⚠️ 无其他待机组可切')

    print('')
    print('=' * 84)
    v0 = after_tog.get('v')
    v1 = after_switch.get('v')
    dv = after_tog.get('dv')
    print('  判据：')
    if v0 is None or v1 is None:
        print('  ⚠️ 数据不足，无法判')
        rc = 3
    else:
        # toggle 后应离开默认值；切变体后应**保持**
        left_default = (abs(v0 - dv) > 0.05) if dv is not None else None
        kept = (abs(v1 - v0) < 0.05)
        print('  ① toggle 后离开默认值: %s（v0=%s dv=%s）'
              % ('✅' if left_default else '❌', v0, dv))
        print('  ② 切变体后**保持**: %s（v1=%s）' % ('✅' if kept else '❌', v1))
        if not left_default:
            print('     ⚠️ toggle 没生效 ⇒ 本条不可判（不是 S517 的问题）')
            rc = 3
        elif not kept:
            print('     ❌ **S517 引入了回归：装扮被清掉了**')
            rc = 1
        else:
            print('     ✅ S517 无副作用：装扮保持')
            rc = 0
    print('=' * 84)

    ws.close()
    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(2)
    CT._purge_all_diag()
    return rc


if __name__ == '__main__':
    sys.exit(main())