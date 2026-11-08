#!/usr/bin/env python3
"""S709 平滑层「影子模式」：先量出真源期望 vs 产品当前行为的差异（不动产品）。

## 为什么先做影子模式（风险最低）
```
`paramExec` 是所有参数写入的唯一裁决点（2505 行都走它）
⇒ 直接改它，风险面覆盖全部已成绿项（WF-16 18/19 / 多模型 A 类播错 0）
⇒ 影子模式：**只测量、不改产品**
   ① 量「真源期望」：按 smooth/revert_smooth 字段算出的平滑轨迹
   ② 量「产品当前」：put(target) 后逐帧采样
   ③ 比对差异 ⇒ 得到"要改多少"的基线
```

## 真源字段（S708 实读）
```
smooth=200  revert_smooth=200  revert=200  start_value=0
mode=2  range=[-2,3]  offset_x=0  offset_y=50
⇒ smooth 单位是**毫秒**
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

    port = 13500
    prof = os.path.join(ROOT, '.diag', 's709_%d' % os.getpid())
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
    print('S709 影子模式：产品当前 put(target) 的行为（逐帧采样）')
    print('=' * 96)

    # 找一个有 smooth 字段的参数（true state 参数）
    print('\n[① 产品现有出口]')
    for nm in ('__l2ParamExecRef', '__l2ParamExecPut', '__l2TruthFor',
               '__l2PSTATE', '__l2Rows'):
        print('  %-20s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    # 逐帧采样：对一个 true-state 参数 put 目标值，看是否平滑
    PROBE = """(()=>{try{
      const core=window.__l2CoreRef();
      const rows=(typeof window.__l2Rows==='function')?window.__l2Rows():[];
      /* 找一个 mode==2 / 有 range 的 true-state 参数 */
      const cands=rows.filter(function(r){
        return r && r.param && r.kind==='circle' && r.range;
      }).slice(0,3);
      const out=[];
      for(const c of cands){
        const ix=core.getParameterIndex(c.param);
        if(ix<0){ out.push({p:c.param, err:'no-idx'}); continue; }
        out.push({p:c.param, ix:ix,
          v:+core.getParameterValueByIndex(ix).toFixed(3),
          mn:+core.getParameterMinimumValue(ix).toFixed(2),
          mx:+core.getParameterMaximumValue(ix).toFixed(2),
          range:c.range, kind:c.kind});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    print('\n[② 候选参数]')
    print('  ', str(ev(PROBE, 30))[:400])

    # 用页面内 rAF 做逐帧采样：put 一个目标值后看轨迹
    print('\n[③ 逐帧采样：直接写 core 参数（绕过 paramExec）看产品是否自带平滑]')
    SAMPLE = """(()=>{try{
      const NM=%s, TGT=%s;
      const core=window.__l2CoreRef();
      const ix=core.getParameterIndex(NM);
      if(ix<0) return 'no-idx';
      const v0=+core.getParameterValueByIndex(ix).toFixed(3);
      window.__s709={nm:NM, v0:v0, tgt:TGT, trace:[]};
      const t0=performance.now();
      /* 直接写 core（这是"无平滑层"的基线） */
      core.setParameterValueByIndex(ix, TGT);
      const tick=function(){
        const v=+core.getParameterValueByIndex(ix).toFixed(4);
        window.__s709.trace.push([Math.round(performance.now()-t0), v]);
        if(performance.now()-t0 < 1200) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      return JSON.stringify({nm:NM, v0:v0, tgt:TGT});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(SAMPLE % (_j.dumps('Stock1'), _j.dumps(1.0)), 30)
    print('  ', r)
    time.sleep(1.6)
    tr = ev("(()=>{try{return JSON.stringify(window.__s709||null);}catch(e){return 'ERR';}})()", 30)
    try:
        d = json.loads(tr)
    except Exception:
        d = {}
    print('\n  轨迹（前 20 点）:')
    for t, v in (d.get('trace') or [])[:20]:
        print('    +%-5s ms  v=%s' % (t, v))
    tr2 = d.get('trace') or []
    if len(tr2) >= 2:
        # 判断：是否一帧内到位
        first_v = tr2[0][1]
        print('')
        print('  v0=%s  target=%s' % (d.get('v0'), d.get('tgt')))
        print('  首个采样（+%sms）v=%s' % (tr2[0][0], first_v))
        if abs(float(first_v) - float(d.get('tgt'))) < 0.01:
            print('  ⇒ **一帧内到位** ⇒ 产品**无平滑层**（直接写渲染值）')
        else:
            print('  ⇒ 有中间值 ⇒ 产品某处已有平滑（需进一步查是谁）')

    print('')
    print('=' * 96)
    print('结论（影子模式基线）')
    print('=' * 96)
    print('''  ⇒ 若「直接写 core」一帧到位，说明：
      · core 本身不提供参数平滑（Cubism 的 setParameterValue 是直写）
      · 真源的平滑完全由 `live2ddrag` 层的 `CustomSmoothValue` 实现
      · 产品 `paramExec` 也是直写 ⇒ **缺的正是这一层**
    ⇒ 要做的是：在 paramExec 里加「目标值 + 每帧向目标平滑」
      用真源 `smooth` 字段（毫秒）做时长
  ''')
    return 0


if __name__ == '__main__':
    sys.exit(main())