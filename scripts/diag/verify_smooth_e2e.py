#!/usr/bin/env python3
"""S719 第3步端到端验证：启用 apply 后，真实渲染值是否按 smooth 平滑。

## 做法（避开 S714/S715 的两个坑）
```
坑① headless 帧间隔 ~285ms > smooth 中位数 100ms ⇒ 用**时长覆盖**拉长到 1500ms
坑② 高频 put 与产品每帧 put 竞态 ⇒ **不用 driver 高频 put**，
     改用「**一次性** put 目标 + 观察 core 值随帧推进」
     （产品每帧 put 0 的问题：本测试选一个产品**不每帧写**的参数）
```

## 判据
```
① 启用前：put(1) ⇒ core **一帧即 1**（基线，S710 已测）
② 启用后：put(1) ⇒ core **按 elapsed/dur 逐步上升**，且与 __l2SmoothShadow 的 val 一致
③ 到达 dur 后：core 稳定在 target
④ 阴性对照：apply=false 时行为必须与基线**完全相同**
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

    port = 13640
    prof = os.path.join(ROOT, '.diag', 's719_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 96)
    print('S719 第3步端到端：apply 开启后 core 值是否平滑')
    print('=' * 96)

    # 通用测试：cfg 参数化，返回轨迹
    def run_case(apply_on, label, dur=1500):
        CASE = """(()=>{try{
          const APPLY=%s, DUR=%s;
          window.__l2SmoothCfg={on:true, apply:APPLY, params:{'Stock2':1}};
          window.__l2SmoothDurOverride={'Stock2':DUR};
          window.__l2SmoothReset&&window.__l2SmoothReset();
          window.__l2SmoothShadow={};
          window.__l2SmoothApplied={};
          window.__l2SmoothPinSkip={};
          const core=window.__l2CoreRef();
          const ix=core.getParameterIndex('Stock2');
          const f=window.__l2ParamExecPut;
          if(typeof f!=='function') return 'no-put';
          f('Stock2',0);
          return new Promise(function(res){
            setTimeout(function(){
              const t0=performance.now();
              out={label:%s, samples:[]};
              window.__case=out;
              /* **只 put 一次**（避开逐帧竞态）；由产品每帧的 state_sets 帮我维持 */
              let putOnce=0;
              const tick=function(){
                const el=Math.round(performance.now()-t0);
                /* 每帧补一次 put（目标恒定 ⇒ 不触发"改目标重置"） */
                if(el<200){ try{ f('Stock2',1); putOnce++; }catch(e){} }
                const sh=window.__l2SmoothShadow['Stock2']||null;
                const av=+core.getParameterValueByIndex(ix).toFixed(4);
                out.samples.push([el, av, sh?+sh.val.toFixed(4):null]);
                /* 限频 25ms（setTimeout(0) 会把页面拖死 ⇒ S719 实测超时） */
                if(el<2400) setTimeout(tick,25); else { window.__caseDone=1; res('done'); }
              };
              setTimeout(tick,25);
            },400);
          });
        }catch(e){return 'ERR:'+e.message;}})()"""
        ev(CASE % ('true' if apply_on else 'false', dur, _j.dumps(label)), 60)
        time.sleep(3.2)
        tr = ev("(()=>{try{return JSON.stringify(window.__case||null);}catch(e){return 'ERR';}})()", 40)
        try:
            return json.loads(tr)
        except Exception:
            return {}

    # 基线（apply=false）
    print('\n[① 基线 apply=false（应一帧到位，与 S710 一致）]')
    d0 = run_case(False, 'apply=false')
    s0 = (d0.get('samples') or [])
    for row in s0[:8]:
        print('    +%-5s ms  core=%-8s shadow=%s' % (row[0], row[1], row[2]))
    core0 = [r[1] for r in s0[:6] if r[1] is not None]
    first_nonzero0 = next((r[1] for r in s0 if r[1] and r[1] > 0.01), None)
    print('    ⇒ 首个非零 core 值 = %s' % first_nonzero0)
    base_instant = (first_nonzero0 is not None and first_nonzero0 >= 0.99)
    print('    ⇒ %s' % ('✅ 基线一帧到位（符合"无平滑"）' if base_instant
                        else '⚠️ 基线不是一帧到位'))

    # 启用（apply=true）
    print('\n[② 启用 apply=true（应逐步上升，与 shadow 一致）]')
    d1 = run_case(True, 'apply=true')
    s1 = (d1.get('samples') or [])
    for row in s1[:16]:
        print('    +%-5s ms  core=%-8s shadow=%s' % (row[0], row[1], row[2]))
    # 判据：core 与 shadow 一致 + 出现中间值
    pairs = [(r[1], r[2]) for r in s1 if r[1] is not None and r[2] is not None]
    same = sum(1 for a, b in pairs if abs(float(a) - float(b)) < 0.02)
    mid = [r[1] for r in s1 if r[1] is not None and 0.02 < r[1] < 0.98]
    print('')
    print('    采样 %d 点；core 与 shadow 一致 %d 点；中间值 %d 个'
          % (len(pairs), same, len(mid)))
    if mid:
        print('    中间值样本: %s' % [round(x, 3) for x in mid[:10]])
    print('    ⇒ %s' % ('✅ 平滑生效（core 逐步上升且与 shadow 一致）'
                        if (mid and same >= len(pairs) * 0.8)
                        else '⚠️ 未观察到平滑'))

    # 计数
    print('')
    print('    applied 计数:', ev("(()=>{try{return JSON.stringify(window.__l2SmoothApplied||{});}"
          "catch(e){return 'ERR';}})()", 25))
    print('    pinSkip 计数:', ev("(()=>{try{return JSON.stringify(window.__l2SmoothPinSkip||{});}"
          "catch(e){return 'ERR';}})()", 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())