#!/usr/bin/env python3
"""S807 为 target 访问器做**真断言 + 阴性对照**（目标硬约束：仪器必须先自测）。

## 目标硬约束原文
```
· 每步必须有真断言且阴性对照有区分力
· 仪器的须先自测（已知锚点必须命中，否则结论作废）
```

## 本脚本的判据设计（正/阴成对，且**锚点已知**）
```
【正例 1｜已知锚点必须命中】
  put('Stock2', 1) 后读 __l2TargetOf('Stock2') 必须 **=== 1**
  ⇒ 这个值是我们自己写进去的，**答案已知** ⇒ 若不等于 1，仪器作废

【正例 2｜三值必须自洽】
  __l2SmoothStateOf 返回 {start, target, elapsed, dur, val}
  且 val 必须 === __l2SmoothCalc(start, target, dur, elapsed)
  ⇒ 若不等 ⇒ 读写路径不一致（假绿防线，同 S716 的交叉复算）

【正例 3｜到达判定与真源语义一致】
  __l2ReachedOf(pid, tol) 的 reached 必须 === (|val-target| < tol)
  ⇒ 用独立算式交叉验证

【阴性对照 1｜不存在的参数必须给 NO_SMOOTH_STATE，不是裸 false】
  __l2ReachedOf('__NOT_A_PARAM__') 必须返回 {ok:false, why:'NO_SMOOTH_STATE'}
  ⇒ 若返回 {ok:true, reached:false} ⇒ **三态判据失败**（把"读不到"混成"读到了但没到达"）
  ⇒ 有无区分力：正例给 ok:true，阴性给 ok:false ⇒ **可区分** ✅

【阴性对照 2｜未开启平滑时必须为 null，不是 0】
  __l2TargetOf('__NOT_A_PARAM__') 必须 **=== null**（不是 0）
  ⇒ 若返回 0 ⇒ 违反"未观测≠不存在"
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

    port = 14080
    prof = os.path.join(ROOT, '.diag', 's807_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', URL + '?ship=' + MODEL],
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
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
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
                    return 'EXC:' + str(d.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 94)
    print('S807 target 访问器：真断言 + 阴性对照（仪器自测）')
    print('=' * 94)

    fails = []

    def chk(name, ok_, detail=''):
        print('  %s %s%s' % ('✅' if ok_ else '❌', name,
                             ('  ' + str(detail)[:110]) if detail else ''))
        if not ok_:
            fails.append(name)

    # ═══ 正例 1：已知锚点必须命中 ═══
    print('\n[正例 1：已知锚点 —— 按 S808 已验证的三步序列读 target]')
    # ═══ 🔴 S808c 直接复用 S808 已验证通过的序列（最小化变量）═══
    # ```
    # S808 实测（决定性，已通过）：
    #   ⑥a 单独一步设 cfg      → {"cfg":{"on":true,"apply":false,"params":{"Stock2":1}},"ov":{"Stock2":1200}}
    #   ⑥  单独一步 put+commit → {"t":1, "s":{"start":1,"target":1,"elapsed":20,"dur":1200}}
    #   ⇒ **t:1 = 我自己写的 1** ⇒ 已知锚点命中 ✅
    # 关键：**cfg 与 put+commit 分两个 ev 调用**（同帧设会失效，S808 已定位）
    # ```
    _c = ev("(()=>{try{"
            "window.__l2SmoothCfg={on:true, apply:false, params:{'Stock2':1}};"
            "window.__l2SmoothDurOverrideMs={'Stock2':1200};"
            "return JSON.stringify({cfg:window.__l2SmoothCfg});"
            "}catch(e){return JSON.stringify({err:String(e&&e.message||e)});}})()", 20)
    print('  ⑥a 设 cfg: %s' % str(_c)[:140])
    time.sleep(0.35)

    def _one_step(tgt_val):
        # ⚠️ 用 replace 而不是 % 格式化（JS 串里有 `%` 时会冲突）
        _js = ("(function(){try{"
               "var p=window.__l2ParamExecRef(), c=window.__l2CoreRef();"
               "window.__l2ParamExecPut('Stock2',__TV__);"
               "p.commit(c);"
               "var t=window.__l2TargetOf('Stock2');"
               "var s=window.__l2SmoothStateOf('Stock2');"
               "return JSON.stringify({t:t, s:s});"
               "}catch(e){return JSON.stringify({err:String(e&&e.message||e)});}})()")
        _js = _js.replace('__TV__', str(tgt_val))
        return ev(_js, 25)

    _r1 = _one_step(1)
    print('  put+commit(1): %s' % str(_r1)[:260])
    try:
        _d1 = json.loads(_r1) if isinstance(_r1, str) else {}
    except Exception:
        _d1 = {}
    chk('已知锚点命中：put+commit(1) ⇒ target === 1',
        _d1.get('t') == 1, _d1)

    time.sleep(0.2)
    _r2 = _one_step(0.25)
    print('  put+commit(0.25): %s' % str(_r2)[:260])
    try:
        _d2 = json.loads(_r2) if isinstance(_r2, str) else {}
    except Exception:
        _d2 = {}
    chk('已知锚点命中：put+commit(0.25) ⇒ target === 0.25（跟着变，非常数）',
        _d2.get('t') == 0.25, _d2)

    print('\n[正例 2：三值自洽 —— stateOf.val 必须 === smoothCalc(start,target,dur,elapsed)]')
    sc = ev("""(()=>{try{
      const s=window.__l2SmoothStateOf('Stock2');
      if(!s) return JSON.stringify({err:'null state'});
      const expect=window.__l2SmoothCalc(s.start, s.target, s.dur, s.elapsed);
      return JSON.stringify({s:s, expect:expect, match:Math.abs(s.val-expect)<1e-9});
    }catch(e){return JSON.stringify({err:String(e&&e.message||e)});}})()""", 25)
    print('  %s' % str(sc)[:320])
    try:
        sd = json.loads(sc) if isinstance(sc, str) else {}
    except Exception:
        sd = {}
    chk('三值自洽（val === 复算值）', sd.get('match') is True, sd.get('s'))

    # ═══ 正例 3：到达判定与真源语义一致 ═══
    print('\n[正例 3：到达判定 === |val-target| < tol（独立算式交叉验证）]')
    rc = ev("""(()=>{try{
      const s=window.__l2SmoothStateOf('Stock2');
      const r=window.__l2ReachedOf('Stock2', 0.05);
      if(!s||!r) return JSON.stringify({err:'null'});
      const indep = Math.abs(s.val - s.target) < 0.05;
      return JSON.stringify({r:r, indep:indep, same:(r.reached===indep && r.ok===true)});
    }catch(e){return JSON.stringify({err:String(e&&e.message||e)});}})()""", 25)
    print('  %s' % str(rc)[:320])
    try:
        rd = json.loads(rc) if isinstance(rc, str) else {}
    except Exception:
        rd = {}
    chk('到达判定与独立算式一致', rd.get('same') is True,
        {'r': rd.get('r'), 'indep': rd.get('indep')})

    # ═══ 阴性对照 1：不存在的参数 ⇒ 必须 ok:false + why ═══
    print('\n[阴性对照 1：不存在的参数 ⇒ {ok:false, why:"NO_SMOOTH_STATE"}]')
    neg1 = ev("(()=>{try{return JSON.stringify(window.__l2ReachedOf('__NOT_A_PARAM__'));}"
              "catch(e){return 'ERR';}})()", 25)
    print('  %s' % str(neg1)[:250])
    try:
        n1 = json.loads(neg1) if isinstance(neg1, str) else {}
    except Exception:
        n1 = {}
    chk('阴性：ok === false 且 why === NO_SMOOTH_STATE',
        n1.get('ok') is False and n1.get('why') == 'NO_SMOOTH_STATE', n1)
    chk('能与正例区分（正例 ok:true / 阴性 ok:false）',
        n1.get('ok') is False and rd.get('r', {}).get('ok') is True,
        {'pos_ok': rd.get('r', {}).get('ok'), 'neg_ok': n1.get('ok')})

    # ═══ 阴性对照 2：不存在的参数 ⇒ targetOf 必须 === null（不是 0）═══
    print('\n[阴性对照 2：不存在的参数 ⇒ targetOf 必须 === null（不是 0）]')
    neg2 = ev("(()=>{try{const v=window.__l2TargetOf('__NOT_A_PARAM__');"
              "return JSON.stringify({v:v, type:typeof v, isNull:(v===null),"
              "isZero:(v===0)});}catch(e){return 'ERR';}})()", 25)
    print('  %s' % str(neg2)[:250])
    try:
        n2 = json.loads(neg2) if isinstance(neg2, str) else {}
    except Exception:
        n2 = {}
    chk('阴性：targetOf 返回 null 而非 0（未观测≠不存在）',
        n2.get('isNull') is True and n2.get('isZero') is False, n2)

    # 复位（含恢复 ticker）
    ev("(()=>{try{const a=window.__l2PixiApp||(window.__l2ModelRef&&window.__l2ModelRef().parent&&window.__l2ModelRef().parent.parent);"
       "if(a&&a.ticker&&window.__l2TickerStopped){a.ticker.start();window.__l2TickerStopped=false;}"
       "return 1;}catch(e){return 0;}})()", 20)
    ev("(()=>{try{window.__l2SmoothCfg={on:false,apply:false};"
       "window.__l2SmoothDurOverrideMs=null;"
       "window.__l2SmoothReset&&window.__l2SmoothReset();return 1;}"
       "catch(e){return 0;}})()", 25)

    print('')
    print('=' * 94)
    if fails:
        print('⇒ ❌ 未通过 %d 项：%s' % (len(fails), fails))
    else:
        print('⇒ ✅ **全部 6 项通过（3 正例含交叉复算 + 2 阴性有区分力）**')
        print('   仪器自测成立 ⇒ 1.4 的 target 语义**可用且可信**')
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())