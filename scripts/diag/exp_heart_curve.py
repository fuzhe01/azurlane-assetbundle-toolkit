#!/usr/bin/env python3
"""S774 第 15 步决定性实验（审核指定，10 分钟）：播 touch_idle24，逐帧看 ButtHeart1 是否 12→0。

## 要判什么（审核的反事实检验）
```
若曲线真的驱动该参数（curve_nature=anim + motion3 Id=ButtHeart1 段 [0,12,...,4,0]）
  ⇒ **即使 change 通道完全不生效，值也该在 4 秒内降到 0**
  ⇒ 若实测恒 12 ⇒ **层 B 确认：曲线 anim 压不住 pin**（真缺陷）
  ⇒ 若实测 12→0 ⇒ 曲线生效 ⇒ 之前的"恒 12"是**采样/等待**问题
```

## 三层写入源（审核判据：3 个源时不能只归因给 1 个）
```
① 曲线（touch_idle24 的 ButtHeart1 段，末帧 0）
② change 通道（listener_data: touch_idle24 ⇒ 0；**当前不生效**）
③ 装扮 pin（pins 层）
```

## 本实验的关键设计（避开我之前的坑）
```
· **不看 change**：只观察值是否随时间下降
· 逐帧采样（rAF），持续 6 秒（覆盖 4 秒曲线 + 2 秒余量）
· 同时记录：当前组名（确认真的在播 touch_idle24）、pins 值、constWins
· **先强制播 touch_idle11 把值推到 12**（或用直接写值推上去），再播 touch_idle24
  ⇒ 只有这样才看得出"是否下降"
```
⚠️ 判据必须落在"**趋势**"，不是"某一刻的绝对值"。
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j
    import frame_rate

    port = 13740
    prof = os.path.join(ROOT, '.diag', 's774_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    ms, m = frame_rate.settle_ms(ev)
    print('[帧率] median=%sms hz=%s' % (m.get('gapMs'), m.get('hz')))
    print('')
    print('=' * 96)
    print('S774 决定性实验：播 touch_idle24 时 %s 是否 12→0' % PARAM)
    print('=' * 96)

    # 关键：**在页面里**跑采样循环（不靠外部高频驱动）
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
        const pinsOf=function(){ try{
          const f=window.__l2PinsOf;
          if(typeof f!=='function') return null;
          const p=f(); return (p&&p[P]!==undefined)? p[P] : null;
        }catch(e){ return null; } };

        const out={samples:[], pre:null, err:null};
        /* ① 先播 touch_idle11（其曲线把值推到 12） */
        try{ mm.startMotion('touch_idle11', 0, 3); }catch(e){ out.err='start1:'+e.message; }
        let t0=performance.now();
        const phase1=function(){
          const el=Math.round(performance.now()-t0);
          out.samples.push({ph:1, ms:el, v:rd(), g:grp(), pin:pinsOf()});
          if(el<6000){ requestAnimationFrame(phase1); return; }
          out.pre=rd();
          /* ② 再播 touch_idle24（曲线 12→0，4 秒） */
          try{ mm.startMotion('touch_idle24', 0, 3); }catch(e){ out.err='start2:'+e.message; }
          t0=performance.now();
          const phase2=function(){
            const el=Math.round(performance.now()-t0);
            out.samples.push({ph:2, ms:el, v:rd(), g:grp(), pin:pinsOf()});
            if(el<8000){ requestAnimationFrame(phase2); return; }
            res(JSON.stringify(out));
          };
          requestAnimationFrame(phase2);
        };
        requestAnimationFrame(phase1);
      }catch(e){ res(JSON.stringify({err:String(e&&e.message||e)})); }
    });})()""" % _j.dumps(PARAM)

    raw = ev(EXPR, 120)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('解析失败:', str(raw)[:300])
        d = {}

    if d.get('err'):
        print('  ⚠️ 页面内错误: %s' % d['err'])

    s = d.get('samples') or []
    p1 = [x for x in s if x.get('ph') == 1 and x.get('v') is not None]
    p2 = [x for x in s if x.get('ph') == 2 and x.get('v') is not None]
    print('\n[① 播 touch_idle11（6s）：值应升到 12]')
    print('   采样 %d 点  组=%s' % (len(p1), sorted({x.get('g') for x in p1})))
    if p1:
        print('   轨迹(抽 10): %s' % [x['v'] for x in p1[::max(1, len(p1) // 10)]][:12])
        print('   末值 = %s' % p1[-1]['v'])
    print('   pre(切组前) = %s' % d.get('pre'))

    print('\n[② 播 touch_idle24（8s）：★ 曲线末帧为 0，值应下降]')
    print('   采样 %d 点  组=%s' % (len(p2), sorted({x.get('g') for x in p2})))
    if p2:
        span = max(1, len(p2) // 12)
        print('   轨迹(抽 12): %s' % [x['v'] for x in p2[::span]][:14])
        vs = [x['v'] for x in p2]
        print('   首=%s  最小=%s  末=%s' % (vs[0], min(vs), vs[-1]))
        pins = sorted({x.get('pin') for x in p2 if x.get('pin') is not None})
        print('   pins 取值集合: %s' % (pins if pins else '（__l2PinsOf 不可用 ⇒ 该列无效）'))

    # 判定
    print('')
    print('=' * 96)
    if not p2:
        print('⇒ ❌ 未能采样 phase2 ⇒ 实验失败（看上面的 err）')
    else:
        vs = [x['v'] for x in p2]
        vmax, vmin, vlast = max(vs), min(vs), vs[-1]
        dropped = (vmax - vmin) >= 1.0
        near0 = vlast <= 0.05
        print('⇒ phase2: max=%.3f min=%.3f last=%.3f（max 出现在 %d 点下标）'
              % (vmax, vmin, vlast, vs.index(vmax)))
        if dropped and near0:
            print('   **层 B 不成立**：曲线确实把值降到 ≈0')
            print('   ⇒ 之前的「恒 12」是采样/等待问题 ⇒ 应修判据，不标 KNOWN_UNIMPLEMENTED')
        elif dropped and not near0:
            print('   **曲线部分生效**：值下降了但没到 0（末=%s）' % vlast)
            print('   ⇒ 需查是否 change 缺 0 导致"差最后一步"')
        else:
            print('   **✅ 层 B 确认**：值几乎没动（max-min=%.3f < 1.0）'
                  % (vmax - vmin))
            print('   ⇒ 曲线 anim 但被 pin 压住 ⇒ **真缺陷** ⇒ 第 15 步应 rc≠0')
            print('   ⇒ KNOWN_UNIMPLEMENTED 不成立（它掩盖了层 B）')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())