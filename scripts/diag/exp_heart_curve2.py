#!/usr/bin/env python3
"""S775 查清「曲线降到 3 就停」的原因（S774 的决定性后续）。

## S774 实测（决定性）
```
播 touch_idle24 后轨迹：12 → 11.4 → 10.8 → ... → 4.2 → **3（末）**
  · 曲线确实在驱动（不是层 B"压不住"）
  · 但停在 **3**，而曲线末帧是 **0**
  · 采样 31 点 ≈ 9.3 秒，曲线 Duration=4.0 秒
⇒ 曲线**播到底了但没到末帧 0**，或**被截断/覆盖在 3**
```

## 三个候选（必须逐个排除）
```
(a) **曲线根本没播到末帧**：4 秒曲线在 3.3Hz 下只有 ~13 帧
    ⇒ 而 motion 的 fadeIn/fadeOut 或 `motionManager.state` 提前结束
(b) **曲线末帧不是 0**：Segments=[0,12,1,1.333,8,2.667,4,4,0] 的最后一段是
    `4,4,0` ⇒ 可能是"从 t=4 处值 4，到 t=4 处值 0"（**零长度段**）
    ⇒ 永远到不了 0（需要在 t=4 那一刻瞬间跳变）
    ⇒ 而实际值是 3，接近 4 但不等 —— 说明采样落在段中
(c) **被别的写入源覆盖在 3**（如 revert、state_sets、pin）

## 本脚本
```
① 解析 Segments 精确形状（Cubism 的段语义：第一段是段数，之后是 [类型,t...]）
② 逐帧采样到 12 秒（远超 4 秒），看是否最终降到 0
③ 同时读 pins / constWins / 当前组，判断有无其它源覆盖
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
PARAM = 'ButtHeart1'


def parse_segments(seg):
    """Cubism motion3 Segments 解析：seg[0] = 段数，之后每段 [type, ...]。"""
    out = []
    n = int(seg[0]) if seg else 0
    i = 1
    for _ in range(n):
        if i >= len(seg):
            break
        ty = seg[i]
        if ty == 0:      # Linear: p0, p1
            out.append(('linear', seg[i + 1], seg[i + 2]))
            i += 3
        elif ty == 1:    # Bezier: p0, c0, c1, p1
            out.append(('bezier', seg[i + 1], seg[i + 2], seg[i + 3], seg[i + 4]))
            i += 5
        elif ty == 2:    # Stepped
            out.append(('stepped', seg[i + 1], seg[i + 2]))
            i += 3
        elif ty == 3:    # InverseStepped
            out.append(('inverse', seg[i + 1], seg[i + 2]))
            i += 3
        else:
            out.append(('unknown_type_%s' % ty,))
            break
    return out


def main():
    # ① 先离线解析 Segments
    p = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion',
                     'touch_idle24.motion3.json')
    d = json.load(open(p, encoding='utf-8'))
    dur = d.get('Meta', {}).get('Duration')
    segs = None
    for c in (d.get('Curves') or []):
        if str(c.get('Id')) == PARAM:
            segs = c.get('Segments')
            break
    print('=' * 96)
    print('S775 解析 %s 的曲线段（touch_idle24）' % PARAM)
    print('=' * 96)
    print('  Duration = %s' % dur)
    print('  Segments = %s' % segs)
    if segs:
        parsed = parse_segments(segs)
        print('  段数声明 = %s' % segs[0])
        print('  解析出 %d 段:' % len(parsed))
        for k, s in enumerate(parsed):
            print('    [%d] %s' % (k, s))
        # 末段与末值
        if parsed:
            last = parsed[-1]
            print('  ⇒ **末段**: %s' % (last,))
            if last[0] in ('linear', 'stepped', 'inverse'):
                print('  ⇒ **末值**: %s（时间 %s）' % (last[2], last[1]))
            elif last[0] == 'bezier':
                print('  ⇒ **末值**: %s（时间 %s）' % (last[4], last[3]))

    # ② 页面内长窗口采样（12 秒，远超 4 秒曲线）
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13760
    prof = os.path.join(ROOT, '.diag', 's775_%d' % os.getpid())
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
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=150):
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
                    dd = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(dd.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 96)
    print('② 页面内 70 秒采样（曲线只 4 秒，看能否最终到 0）')
    print('=' * 96)

    EXPR = """(()=>{return new Promise(function(res){
      try{
        const P=%s;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!core||!mm){ res(JSON.stringify({err:'no core/mm'})); return; }
        const ix=core.getParameterIndex(P);
        const rd=function(){ try{ return +core.getParameterValueByIndex(ix).toFixed(4); }catch(e){ return null; } };
        const grp=function(){ try{ return String((mm.state&&mm.state.currentGroup)||''); }catch(e){ return '?'; } };
        const out={samples:[], info:null};
        /* 推到 12 */
        try{ mm.startMotion('touch_idle11', 0, 3); }catch(e){}
        let t0=performance.now();
        const p1=function(){
          if(performance.now()-t0 < 5000){ requestAnimationFrame(p1); return; }
          /* 记录 motionManager 状态（判断曲线是否已结束） */
          try{
            out.info={cur:grp(),
                      isFinished:(mm.state&&mm.state.isFinished)? !!mm.state.isFinished(mgrCurrent()) : null,
                      reserved:!!(mm.state&&mm.state.reservedMotion),
                      stateKeys:Object.keys(mm.state||{})};
          }catch(e){ out.info={err:String(e.message)}; }
          try{ mm.startMotion('touch_idle24', 0, 3); }catch(e){}
          t0=performance.now();
          const p2=function(){
            const el=Math.round(performance.now()-t0);
            out.samples.push({ms:el, v:rd(), g:grp()});
            if(el<70000){ requestAnimationFrame(p2); return; }
            res(JSON.stringify(out));
          };
          requestAnimationFrame(p2);
        };
        function mgrCurrent(){ return null; }
        requestAnimationFrame(p1);
      }catch(e){ res(JSON.stringify({err:String(e&&e.message||e)})); }
    });})()""" % _j.dumps(PARAM)

    raw = ev(EXPR, 150)
    try:
        dd = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('解析失败:', str(raw)[:300])
        dd = {}
    if dd.get('err'):
        print('  ⚠️ %s' % dd['err'])
    if dd.get('info'):
        print('  motionManager 状态: %s' % json.dumps(dd['info'], ensure_ascii=False)[:220])

    s = dd.get('samples') or []
    print('\n  采样 %d 点' % len(s))
    if s:
        span = max(1, len(s) // 20)
        for x in s[::span]:
            print('    +%-6s ms  v=%-8s g=%s'
                  % (x.get('ms'), x.get('v'), x.get('g')))
        vs = [x['v'] for x in s if x.get('v') is not None]
        if vs:
            print('\n  首=%s  最小=%s  末=%s' % (vs[0], min(vs), vs[-1]))
            # 找最后一次变化
            lastchg = None
            for k in range(1, len(vs)):
                if abs(vs[k] - vs[k - 1]) > 0.01:
                    lastchg = k
            print('  最后一次变化在第 %s 点（共 %d）' % (lastchg, len(vs)))
            if lastchg is not None and lastchg >= len(vs) - 2:
                print('  ⇒ **到窗口结束时仍在变化** ⇒ 20 秒不够')
            elif lastchg is not None:
                print('  ⇒ 停止变化于第 %s 点（t≈%s ms）⇒ 之后恒定 %s'
                      % (lastchg, s[lastchg].get('ms'), vs[-1]))

    print('')
    print('=' * 96)
    if segs:
        parsed = parse_segments(segs)
        if parsed:
            last = parsed[-1]
            endv = last[2] if last[0] in ('linear', 'stepped', 'inverse') else (
                last[4] if last[0] == 'bezier' else None)
            print('⇒ 曲线**声明末值** = %s' % endv)
            print('⇒ 实测末值 = %s' % (vs[-1] if s and vs else '?'))
            if endv is not None and s and vs and abs(float(endv) - vs[-1]) < 0.2:
                print('   ⇒ ✅ 实测与曲线末值一致 ⇒ **曲线播到底了** ⇒ 真源就该停在 %s' % endv)
            elif endv is not None and s and vs:
                print('   ⇒ ❌ 实测(%s) ≠ 曲线末值(%s) ⇒ 有截断/覆盖' % (vs[-1], endv))
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())