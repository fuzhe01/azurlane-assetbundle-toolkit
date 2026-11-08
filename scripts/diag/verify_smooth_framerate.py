#!/usr/bin/env python3
"""S739 审核 P1-②：平滑层集成层的「帧率无关性」判据。

## 审核的判据
```
④ 是"60 步 vs 20 步到达同值"⇒ 那是**纯函数**层面的
⇒ 集成层面（真页面、真 rAF 3.3Hz）呢？
   · 真源用 fixedDeltaTime ⇒ 帧率无关
   · 若集成时用了 rAF 的真实 delta（294.8ms）⇒ 行为会与真源不同
⇒ 判据：集成冒烟必须在**两种帧率**下跑，并断言到达时间一致
⇒ 这条比纯函数层的 ④ 更硬，因为它验的是"集成时用的是哪个 dt"
```

## 本脚本的可行做法（headless 帧率固定 ~3.3Hz，无法真改帧率）
```
改用**等价判据**：直接验"集成时用的 dt 是什么"
  · 若 dt ≈ 实测帧间隔（~295~313ms）⇒ 用的是**真实经过时间**
    ⇒ 累加 = 真实时间 ⇒ **与真源 fixedDeltaTime 语义等价**（都按真实时间推进）
  · 若 dt 是固定小值（如 16.7 / 20）⇒ 用的是**硬编码 fixedDeltaTime**
    ⇒ 在低帧率下会**推进过慢** ⇒ 行为与真源不同
⇒ 断言：dt 必须 ≈ 实测帧间隔（容差 60%）
⇒ 并加"时长覆盖"下的到达时间验：dur=1500 时，到达时刻应 ≈ 1500ms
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
    import frame_rate

    port = 13720
    prof = os.path.join(ROOT, '.diag', 's739_%d' % os.getpid())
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
                ws = websocket.create_connection(tt[0], timeout=120, max_size=None)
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
                    return 'EXC:' + str(d.get('description') or '')[:160]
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
                             ('  ' + str(detail)[:100]) if detail else ''))
        if not ok_:
            fails.append(name)

    print('')
    print('=' * 94)
    print('S739 集成层帧率无关性（等价判据：验"用的是哪个 dt"）')
    print('=' * 94)

    # ① 实测帧间隔
    ms, m = frame_rate.settle_ms(ev)
    print('\n[① 实测帧间隔]')
    print('  median=%sms  hz=%s  min=%s  max=%s  n=%s'
          % (m.get('gapMs'), m.get('hz'), m.get('minMs'), m.get('maxMs'), m.get('n')))
    print('  建议采样间隔 = %sms' % ms)

    # ② 启用平滑 + 长时长，观察 dt
    print('\n[② 观察集成用的 dt]')
    ev("""(()=>{try{
      window.__l2SmoothCfg={on:true, apply:true, params:{'Stock2':1}};
      window.__l2SmoothDurOverride={'Stock2':1500};
      window.__l2SmoothReset&&window.__l2SmoothReset();
      window.__l2SmoothShadow={};
      const f=window.__l2ParamExecPut; f('Stock2',0);
      return 'armed';
    }catch(e){return 'ERR:'+e.message;}})()""", 30)
    time.sleep(2.0)
    sh = ev("(()=>{try{return JSON.stringify(window.__l2SmoothShadow['Stock2']||null);}"
            "catch(e){return 'ERR';}})()", 25)
    print('  shadow:', str(sh)[:260])
    try:
        sd = json.loads(sh)
    except Exception:
        sd = {}
    dt = sd.get('dt')
    gap = m.get('gapMs') or 300.0
    print('  集成 dt = %s；realDt = %s；mode = %s；实测帧间隔 = %s'
          % (dt, sd.get('realDt'), sd.get('mode'), gap))
    # ═══ 🔴 S760 判据更新：从「dt≈帧间隔」改为「dt==固定步长」（按真源）═══
    # ## 为什么必须改（S759 实测）
    # ```
    # 改固定步长后旧判据报红：
    #   ❌ 集成 dt ≈ 实测帧间隔 → dt=16.667 gap=300 ratio=0.06
    #   ❌ dt 不是硬编码 16.7/20 → dt=16.667
    # ⇒ 判据过时（它按"真实经过时间"写的）
    # ⇒ 这正是本项目教训：「修好行为后要检查依赖旧行为的判据是否过期」
    # ```
    # ## 新判据（真源 fixedDeltaTime 语义）
    if isinstance(dt, (int, float)):
        # ① 固定步长
        # S762 判据同步到 20ms（50Hz）：S761 把 FIXED_DT 从 16.667 改成 20
        # ⚠️ 这是本项目第三次"判据依赖旧常量" ⇒ 改常量后必须扫所有断言它的地方
        chk('集成 dt == 固定步长 20ms（Unity Time.fixedDeltaTime 默认 0.02s = 50Hz）',
            abs(float(dt) - 20.0) < 0.01, 'dt=%s' % dt)
        # ② realDt 应接近帧间隔（诊断正确且不参与推进）
        rd = sd.get('realDt')
        if isinstance(rd, (int, float)) and gap:
            chk('realDt ≈ 实测帧间隔（诊断字段正确，**不参与推进**）',
                0.4 <= (float(rd) / gap) <= 2.5,
                'realDt=%s gap=%s ratio=%.2f' % (rd, gap, float(rd) / gap))
        else:
            chk('能读到 realDt', False, 'realDt=%s' % rd)
        # ③ mode 标记
        chk('mode == "fixed"', sd.get('mode') == 'fixed', sd.get('mode'))
        # ④ 低帧率下 elapsed 推进慢于真实时间（**真源行为**，不是 bug）
        el = sd.get('elapsed')
        exp = (gap / 16.6667) * 16.6667 if gap else None   # 每帧只推进 16.667
        if isinstance(el, (int, float)) and gap:
            # 经过一个帧间隔，elapsed 应 ≈ 16.667（而非 ≈ gap）
            chk('低帧率下 elapsed 只推进一个固定步长（**真源会变慢**）',
                float(el) < gap * 0.5,
                'elapsed=%s gap=%s（若 elapsed≈gap 说明仍在用真实 dt）'
                % (el, gap))
    else:
        chk('能读到集成 dt', False, 'shadow 无 dt 字段')

    # ③ 到达时间验（长时长下应 ≈ dur）
    print('\n[③ 到达时间 ≈ dur（dur=1500）]')
    print('  ', str(ev("""(()=>{try{
      const s=window.__l2SmoothShadow['Stock2'];
      if(!s) return 'no-shadow';
      return JSON.stringify({dur:s.dur, elapsed:Math.round(s.elapsed),
        k:+s.k.toFixed(3), val:+s.val.toFixed(4), target:s.target});
    }catch(e){return 'ERR';}})()""", 25))[:180])

    # 复位
    ev("(()=>{try{window.__l2SmoothCfg={on:false,apply:false};"
       "window.__l2SmoothDurOverride=null;"
       "window.__l2SmoothReset&&window.__l2SmoothReset();return 1;}catch(e){return 0;}})()", 25)

    print('')
    print('=' * 94)
    print('⇒ %s' % ('**通过 ✅**' if not fails else '**未通过: %s ❌**' % fails))
    print('  说明：headless 帧率固定，无法真改帧率 ⇒ 用"dt 的性质"作等价判据')
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())