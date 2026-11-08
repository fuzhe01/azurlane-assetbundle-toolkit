#!/usr/bin/env python3
"""S805 核实阶段1.2/1.4 是否已由平滑层真正补齐（不是看注释，是实测语义）。

## 背景
```
PROJECT_STATUS 2.10.4 记：
  1.2 快照语义对齐 RefreshParameterStore ⚠️ 部分（三值语义未对齐）
  1.4 门改读参数 target 不读 core      ⚠️ 部分（产品全程读 core 渲染值，无 target 概念）
  ⇒ 两项同一根因：paramExec 缺「三值 + per-drag smooth」

而 S713-S804 做了平滑层（_smSt = {start,target,dur,elapsed} + _smCalc + apply）
⇒ **理论上已提供三值语义** ⇒ 1.2/1.4 可能已解决，但状态没更新
```

## 1.4 的实质：真源"门"读 `parameterTargetValue`，产品读 `core` 渲染值
```
真源 live2ddrag.lua:824 附近：
  if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
      if math.abs(parameterValue - parameterTargetValue) < 0.05 then setParameterValue(target)
⇒ 即：**判断"是否到达"用 target，不用当前渲染值**

产品当前：commit 里写 core，下一次读 core ⇒ **没有 target 概念**
⇒ 平滑层的 `_smSt[pid].target` 正是这个 target
⇒ 判据：平滑层开启(apply)时，是否**存在一处"用 target 判定到达"的实现**
```

## 本脚本要验的三件事
```
① 平滑层的三值语义是否可用（start/target/elapsed 三个值都能读到且一致）
② 是否存在"读 target 而非 core"的判定点（1.4 的实质）
③ 快照语义（saveParameters/loadParameters）与平滑层是否冲突（1.2 的实质）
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

    port = 14060
    prof = os.path.join(ROOT, '.diag', 's805_%d' % os.getpid())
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
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S805 核实 1.2 三值快照 / 1.4 门读 target')
    print('=' * 96)

    # ① 三值语义可用性
    print('\n[① 平滑层三值语义（start/target/elapsed）]')
    print('  出口存在性: ' + str(ev("""(()=>{try{
      const names=['__l2SmoothCalc','__l2SmoothExpect','__l2SmoothShadow',
                   '__l2SmoothCfg','__l2SmoothReset','__l2SmoothDurOverrideMs',
                   '__l2SmoothMultiSkip','__l2SmoothApplied','__l2PinsOf',
                   '__l2DtCap'];
      const o={};
      for(const n of names){ o[n]=typeof window[n]; }
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 25))[:500])

    # ② 开启平滑（apply=false，只看影子），观察三值
    print('\n[② 开启影子，观察三值推进]')
    print('  ' + str(ev("""(()=>{try{
      window.__l2SmoothCfg={on:true, apply:false, params:{'Stock2':1}};
      window.__l2SmoothDurOverrideMs={'Stock2':1200};
      window.__l2SmoothShadow={};
      window.__l2SmoothReset&&window.__l2SmoothReset();
      const f=window.__l2ParamExecPut;
      if(typeof f!=='function') return 'no put';
      f('Stock2',1);
      return 'armed';
    }catch(e){return 'ERR:'+e.message;}})()""", 25))[:200])
    time.sleep(1.4)
    sh = ev("(()=>{try{return JSON.stringify(window.__l2SmoothShadow['Stock2']||null);}"
            "catch(e){return 'ERR';}})()", 25)
    print('  shadow: %s' % str(sh)[:400])
    try:
        sd = json.loads(sh) if isinstance(sh, str) else {}
    except Exception:
        sd = {}
    three = all(k in sd for k in ('start', 'target', 'elapsed'))
    print('  ⇒ 三值齐全(start/target/elapsed): %s' % three)
    if three:
        print('     start=%s target=%s elapsed=%s dur=%s k=%s'
              % (sd.get('start'), sd.get('target'), sd.get('elapsed'),
                 sd.get('dur'), sd.get('k')))

    # ③ 1.4 的实质：是否存在"读 target 判定到达"的点
    print('\n[③ 1.4 门读 target —— 是否存在用 target 而非 core 的判定点]')
    print('  ' + str(ev("""(()=>{try{
      /* 检查 paramExec 的导出里是否有 target 概念的访问器 */
      const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
      const o={peType:typeof pe, peKeys: pe?Object.keys(pe):null};
      /* 平滑影子本身就是 target 的载体 */
      o.shadowIsTargetStore = !!(window.__l2SmoothShadow);
      /* 检查是否有 __l2TargetOf / __l2SmoothTarget 之类出口 */
      o.targetExports={};
      for(const n of ['__l2TargetOf','__l2SmoothTarget','__l2Target',
                      '__l2ParamTarget','__l2SmoothStateOf']){
        o.targetExports[n]=typeof window[n];
      }
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 25))[:600])

    # ④ 复位
    ev("(()=>{try{window.__l2SmoothCfg={on:false,apply:false};"
       "window.__l2SmoothDurOverrideMs=null;"
       "window.__l2SmoothReset&&window.__l2SmoothReset();return 1;}"
       "catch(e){return 0;}})()", 25)

    print('')
    print('=' * 96)
    print('⇒ 判据')
    print('  · 三值齐全 ⇒ 1.2 的"三值语义"**已由平滑层提供**（但需确认 saveParameters 不冲突）')
    print('  · 若存在 target 访问器 ⇒ 1.4 有落地基础；若**没有**导出 ⇒ 产品仍"无 target 概念"')
    print('    ⇒ 但平滑层内部有 _smSt[pid].target ⇒ 语义存在，只是**没有对外可读的判定点**')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())