#!/usr/bin/env python3
"""S717 平滑层独立验收（审核七条判据，用纯函数验算法 + 交叉复算）。

## 审核的七条判据
```
① 从起点线性插值（单调，非"逼近"）
② **用时 ≈ smooth 字段**（毫秒）              ← 最关键
③ 阴性对照：未启用者一帧内到位
④ 帧率无关性：两种帧率下到达时间基本相同（±20%）
⑤ 二次改目标：真源是「起点=旧目标」⇒ **会产生跳变**（不许按直觉判"无跳变"）
⑥ 到达后静止（T 后不再变化）
⑦ clamp：途中值不超 range
```

## 本脚本做法（S716 依据）
```
· 验**算法** ⇒ 调 `__l2SmoothCalc` 纯函数（不受产品每帧 put 干扰）
· **交叉复算** ⇒ `__l2SmoothExpect` 独立写一遍公式，两者必须逐点一致
  （若不等 ⇒ _smCalc 有 bug ⇒ 假绿防线）
· 验**集成** ⇒ 留到第 3 步端到端冒烟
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

    port = 13620
    prof = os.path.join(ROOT, '.diag', 's717_%d' % os.getpid())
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

    fails = []

    def chk(name, ok_, detail=''):
        print('  %s %s%s' % ('✅' if ok_ else '❌', name,
                             ('  ' + str(detail)[:70]) if detail else ''))
        if not ok_:
            fails.append(name)

    print('')
    print('=' * 96)
    print('S717 平滑层算法验收（七条判据）')
    print('=' * 96)

    print('\n[出口就绪]')
    for nm in ('__l2SmoothCalc', '__l2SmoothExpect', '__l2SmoothShadow',
               '__l2SmoothCfg', '__l2SmoothReset', '__l2SmoothDurOverride'):
        print('  %-24s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    # 构建测试矩阵（纯函数，页面内执行）
    MATRIX = """(()=>{try{
      const C=window.__l2SmoothCalc, E=window.__l2SmoothExpect;
      if(typeof C!=='function'||typeof E!=='function') return 'no-exports';
      const out={};
      /* ① 线性性：start=0,target=1,dur=1000 ⇒ elapsed 从 0 到 1000 均匀采 11 点 */
      const lin=[];
      for(let e=0;e<=1000;e+=100){
        lin.push([e, +C(0,1,1000,e).toFixed(6), +E(0,1,1000,e).toFixed(6)]);
      }
      out.lin=lin;
      /* ② 用时：t=elapsed=dur 时必须精确等于 target */
      out.atEnd={v:+C(0,1,1000,1000).toFixed(9), want:1};
      out.overEnd={v:+C(0,1,1000,5000).toFixed(9), want:1};   /* 超过也必须钳在 target */
      /* ③ 无平滑（dur=0）⇒ 立即到位 */
      out.noDur={v:+C(0,1,0,0).toFixed(9), want:1};
      /* ④ 帧率无关性：同样 dur=1000，用两种 dt 步进到 1000 */
      let a=0, ea=0; const A=[];
      while(ea<1000){ ea+=1000/60; a=C(0,1,1000,ea); A.push(+a.toFixed(4)); }
      let b=0, eb=0; const B=[];
      while(eb<1000){ eb+=1000/20; b=C(0,1,1000,eb); B.push(+b.toFixed(4)); }
      out.rate={final60:A[A.length-1], final20:B[B.length-1],
                n60:A.length, n20:B.length};
      /* ⑤ 二次改目标：真源语义 = 起点变成**旧目标** */
      const oldTarget=1, newTarget=0;
      out.retarget={start:oldTarget, v0:+C(oldTarget,newTarget,1000,0).toFixed(6),
                    vMid:+C(oldTarget,newTarget,1000,500).toFixed(6)};
      /* ⑥ 到达后静止：elapsed 继续增（超 dur）值不变 */
      out.still=[+C(0,1,1000,1000).toFixed(9), +C(0,1,1000,1200).toFixed(9),
                 +C(0,1,1000,9999).toFixed(9)];
      /* ⑦ clamp：elapsed 为负 ⇒ 必须钳到 start */
      out.neg={v:+C(0,1,1000,-50).toFixed(9), want:0};
      /* ⑧ 反向（target<start）也必须单调 */
      out.desc=[0,250,500,750,1000].map(function(e){
        return +C(1,0,1000,e).toFixed(6); });
      /* ⑨ 交叉复算：C 与 E 必须逐点一致 */
      let mism=0;
      for(let e=-100;e<=1200;e+=37){
        for(const [s,t] of [[0,1],[1,0],[-1,1],[0.5,0.7]]){
          if(Math.abs(C(s,t,777,e)-E(s,t,777,e))>1e-12) mism++;
        }
      }
      out.crossMismatch=mism;
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(MATRIX, 40)
    try:
        d = json.loads(r)
    except Exception:
        print('  ❌ 测试矩阵执行失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 1

    print('')
    print('--- ① 线性插值（start=0→target=1, dur=1000ms）---')
    lin = d.get('lin') or []
    for e, v, x in lin:
        print('    elapsed=%-5s  v=%-10s  复算=%-10s' % (e, v, x))
    exp_lin = [round(i / 10, 6) for i in range(11)]
    got_lin = [v for _, v, _ in lin]
    chk('① 线性（等间隔 elapsed ⇒ 值等差）',
        all(abs(g - x) < 1e-6 for g, x in zip(got_lin, exp_lin)), got_lin[:5])

    print('')
    print('--- ② 用时 ≈ dur（到达精度）---')
    chk('② elapsed==dur 时精确等于 target',
        abs(d['atEnd']['v'] - 1) < 1e-9, d['atEnd'])
    chk('② elapsed 超过 dur 仍钳在 target',
        abs(d['overEnd']['v'] - 1) < 1e-9, d['overEnd'])

    print('')
    print('--- ③ 阴性对照：无平滑（dur=0）立即到位 ---')
    chk('③ dur=0 ⇒ 直接给目标（一帧到位）',
        abs(d['noDur']['v'] - 1) < 1e-9, d['noDur'])

    print('')
    print('--- ④ 帧率无关性（60 步 vs 20 步到达同值）---')
    rt = d.get('rate') or {}
    print('    60 步: final=%s (n=%s)   20 步: final=%s (n=%s)'
          % (rt.get('final60'), rt.get('n60'),
             rt.get('final20'), rt.get('n20')))
    f60, f20 = rt.get('final60'), rt.get('final20')
    chk('④ 两种步长到达值基本相同（±20%）',
        (f60 is not None and f20 is not None
         and abs(float(f60) - float(f20)) <= 0.2),
        'Δ=%s' % (abs(float(f60 or 0) - float(f20 or 0))))

    print('')
    print('--- ⑤ 二次改目标：真源是「起点=旧目标」⇒ 会产生跳变 ---')
    rtg = d.get('retarget') or {}
    print('    新起点=%s  插值 v0=%s  vMid=%s'
          % (rtg.get('start'), rtg.get('v0'), rtg.get('vMid')))
    chk('⑤ 起点=旧目标（v0 等于旧目标=1，不是当前渲染值）',
        abs(float(rtg.get('v0') or 0) - 1) < 1e-9, rtg)

    print('')
    print('--- ⑥ 到达后静止 ---')
    st = d.get('still') or []
    print('    %s' % st)
    chk('⑥ T 后值不再变化', len(st) == 3 and len(set(st)) == 1, st)

    print('')
    print('--- ⑦ clamp（elapsed 为负 ⇒ 钳到 start）---')
    chk('⑦ elapsed<0 ⇒ 值为 start',
        abs(d['neg']['v'] - 0) < 1e-9, d['neg'])

    print('')
    print('--- ⑧ 反向（target<start）也单调 ---')
    de = d.get('desc') or []
    print('    %s' % de)
    chk('⑧ 反向单调递减',
        all(de[i] >= de[i + 1] - 1e-9 for i in range(len(de) - 1)), de)

    print('')
    print('--- ⑨ 交叉复算（C 与 E 逐点一致）---')
    chk('⑨ 两份实现零不一致（防"验的和跑的不是一个"）',
        d.get('crossMismatch') == 0, 'mismatch=%s' % d.get('crossMismatch'))

    print('')
    print('=' * 96)
    print('⇒ %s' % ('**七条判据全部通过 ✅**' if not fails
                    else '**未通过 %d 条 ❌**：%s' % (len(fails), fails)))
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())