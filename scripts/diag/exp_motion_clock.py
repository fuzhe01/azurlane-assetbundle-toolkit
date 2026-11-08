#!/usr/bin/env python3
"""S792 直接测 motion 时钟推进率（不猜，直接量）。

## 已确认的 vendor 链条（S791，逐字）
```
L196866  this.deltaTime += dt;         // dt = PIXI ticker delta（毫秒）
L196894  this.elapsedTime += dt;
L198182  if (this.deltaTime) { this.internalModel.update(this.deltaTime, this.elapsedTime); this.deltaTime = 0; }
L215154  update(dt, now) { dt /= 1e3; now /= 1e3;
L215157      motionManager.update(this.coreModel, now); }
⇒ motion 的时间 = elapsedTime/1000（秒）
⇒ 若 ticker delta ≈300ms ⇒ elapsedTime 每秒涨 1000ms ⇒ motion 时间按**真实时间**推进
⇒ **曲线应 4 秒内 12→0**
```
## 而实测只有 ~1/3 的速度（S789 A/B 同条件：12→7.8 / 8s）
```
⇒ 必须直接量 motion 的**内部时间**，而不是从参数值反推
```

## 本脚本的测法（不依赖 state 字段）
```
① 给 `motionManager.update` 打一个**只读**探针：
   包装它，记录 (now 参数) 与 真实 performance.now() 的对应
   ⇒ 得到 motion 时钟 vs 真实时钟的比值
② 同时记录 curve 求值后的参数值（在 afterMotionUpdate 读）
   ⇒ 得到"曲线认为该是多少" vs "实际是多少"
③ 抹掉所有其它写入源（pin 已证无关；再确认 stateApply 是否在写）
   ⇒ 读 __l2ParamExec 的 cells，看该参数是否被 stateApply 每帧 put
```

⚠️ 本脚本**只读**（不改产品行为），探针用完即还原。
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
PARAM = 'ButtHeart1'
GROUP = 'touch_idle24'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13900
    prof = os.path.join(ROOT, '.diag', 's792_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:220]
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
    print('=' * 98)
    print('S792 直接测 motion 时钟推进率')
    print('=' * 98)

    R = """(()=>{return new Promise(function(res){
      try{
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        if(!mm||!core){ res(JSON.stringify({err:'no mm/core'})); return; }
        const ix=core.getParameterIndex(%(P)s);
        const rd=function(){try{return +core.getParameterValueByIndex(ix).toFixed(4);}catch(e){return null;}};

        /* ── 给 motionManager.update 打只读探针 ── */
        const orig=mm.update.bind(mm);
        const recs=[];
        mm.update=function(model, now){
          const tReal=performance.now();
          const r=orig(model, now);
          const after=rd();          /* afterMotionUpdate 之前的一刻 */
          recs.push({now:now, tReal:tReal, after:after});
          return r;
        };

        /* ── 读 beforeModelUpdate / afterMotionUpdate 的两个时刻值 ── */
        const marks=[];
        const onAfter=()=>{ marks.push({tag:'afterMotion', v:rd(), t:performance.now()}); };
        const onBefore=()=>{ marks.push({tag:'beforeModel', v:rd(), t:performance.now()}); };
        im.on('afterMotionUpdate', onAfter);
        im.on('beforeModelUpdate', onBefore);

        /* ── 读该参数是否被 stateApply 每帧 put ── */
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        const cellsBefore=pe&&pe.cells?{n:pe.cells.size}:null;

        try{ mm.startMotion(%(G)s,0,3); }catch(e){}
        const t0=performance.now();
        setTimeout(function(){
          im.off('afterMotionUpdate', onAfter);
          im.off('beforeModelUpdate', onBefore);
          mm.update=orig;                       /* 还原 */
          const cells=pe&&pe.cells?{n:pe.cells.size, has:pe.cells.has(%(P)s)}:null;
          res(JSON.stringify({recs:recs.slice(0,40), marks:marks.slice(0,40),
                              cellsBefore:cellsBefore, cellsAfter:cells}));
        }, 6000);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()""" % {'P': _j.dumps(PARAM), 'G': _j.dumps(GROUP)}

    raw = ev(R, 100)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])

    recs = d.get('recs') or []
    marks = d.get('marks') or []
    print('\n[① motion 时钟 vs 真实时钟]（recs=%d）' % len(recs))
    if len(recs) >= 3:
        t_r0, t_r1 = recs[0]['tReal'], recs[-1]['tReal']
        n_r0, n_r1 = recs[0]['now'], recs[-1]['now']
        real_s = (t_r1 - t_r0) / 1000.0
        motion_s = (n_r1 - n_r0)
        print('  真实经过 = %.3f 秒' % real_s)
        print('  motion now 进展 = %.3f 秒' % motion_s)
        print('  ⇒ **比值 = %.4f**（1.0 = 同步；0.067 = 固定20ms步长；0.33 = 慢3倍）'
              % (motion_s / real_s if real_s else 0))
        print('\n  逐帧（now, 真实ms, 参数值）:')
        for x in recs[:12]:
            print('    now=%-8.4f  t=%-8.1f  v=%s'
                  % (x['now'], x['tReal'] - t_r0, x['after']))
        # 每帧 now 增量
        dn = [recs[i]['now'] - recs[i - 1]['now'] for i in range(1, len(recs))]
        dt = [(recs[i]['tReal'] - recs[i - 1]['tReal']) / 1000.0 for i in range(1, len(recs))]
        if dn:
            print('\n  每帧 now 增量: 中位=%.4f  最小=%.4f  最大=%.4f'
                  % (sorted(dn)[len(dn) // 2], min(dn), max(dn)))
            print('  每帧真实增量: 中位=%.4f  最小=%.4f  最大=%.4f'
                  % (sorted(dt)[len(dt) // 2], min(dt), max(dt)))

    print('\n[② afterMotion 与 beforeModel 两个时刻的差值]（marks=%d）' % len(marks))
    pairs = []
    for i in range(len(marks) - 1):
        if marks[i]['tag'] == 'afterMotion' and marks[i + 1]['tag'] == 'beforeModel':
            pairs.append((marks[i]['v'], marks[i + 1]['v']))
    for a, b in pairs[:8]:
        print('    afterMotion=%-8s beforeModel=%-8s  %s'
              % (a, b, ('相同' if a == b else '**不同 ⇒ 中间被改**')))
    if pairs:
        diffn = sum(1 for a, b in pairs if a != b)
        print('  ⇒ %d/%d 对**不同** ⇒ 若不同，说明 afterMotion→beforeModel 之间有人写' % (diffn, len(pairs)))

    print('\n[③ stateApply 是否每帧 put 该参数]')
    print('  cellsBefore=%s' % json.dumps(d.get('cellsBefore')))
    print('  cellsAfter =%s' % json.dumps(d.get('cellsAfter')))

    print('')
    print('=' * 98)
    print('⇒ 判据')
    print('  ① 比值 ≈1.0 ⇒ motion 按真实时间 ⇒ 曲线应 4s 到 0')
    print('     ⇒ 而参数不到 0 ⇒ 被别的源覆盖 ⇒ 看 ②③')
    print('  ② 若 afterMotion ≠ beforeModel ⇒ **中间有写入源** ⇒ 定位它')
    print('  ③ 若 cellsAfter.has(PARAM)=true ⇒ stateApply 在写它')
    print('=' * 98)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())