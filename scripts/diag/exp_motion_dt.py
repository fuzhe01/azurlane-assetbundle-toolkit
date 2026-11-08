#!/usr/bin/env python3
"""S791 决定性：曲线按"哪个时间"求值 —— 查 model.update 收到的 dt。

## S789 已排除 pin（决定性）
```
A（保持 pin）与 B（手动删 pin）的轨迹**完全一样**：
  12 → 11.7 → 11.4 → … → 7.8（8 秒内）
⇒ **清 pin 毫无影响 ⇒ 不是 pin 拖慢** ⇒ 审核的"pin 让路不彻底"也不成立
⇒ 真实速度 = 0.3/帧 × 3.3 帧/秒 = **1 单位/秒**
   而曲线 12/4s = **3 单位/秒** ⇒ **慢 3 倍**
（注意：不是 11 倍。我 S775 算的 5.4 倍、审核说 11 倍，都不准；
 本次 A/B 同条件测得 12→7.8 / 8s = 0.525/s ⇒ 慢 5.7 倍；
 若按 12→0 需 (12/0.3)=40 帧 ≈ 12s ⇒ 慢 3 倍。两种算法都有误差，
 **必须直接读 dt 才能定性**）
```

## 三个候选（本脚本逐个判定）
```
(a) **motion 的时间按 `Time.deltaTime`（真实帧间隔）累加** ⇒ 12/4s 应准时
    ⇒ 实测慢 ⇒ 排除
(b) motion 的时间按**固定步长 20ms** 累加（S759 我把参数平滑改成固定步长）
    ⇒ 3.3Hz 下每帧只推进 20ms ⇒ 比真实 300ms **慢 15 倍**
    ⇒ 而实测只慢 3~5 倍 ⇒ **不是纯固定步长**
(c) **混合**：motion 用真实 dt，但 `coreModel.update` 或曲线求值用别的时钟
    ⇒ 需读代码 + 读运行时值
```

## 本脚本
```
① 读 vendor 的 `CubismMotion.updateParameters` 里 time 怎么累加
② 运行时读 `mm.state._currentTime`（或等价字段）随真实时间的变化率
   ⇒ 若 /真实秒 ≈ 1 ⇒ motion 时间=真实时间 ⇒ 曲线应准时 ⇒ 排除(b)
   ⇒ 若 /真实秒 ≈ 0.067 (1/15) ⇒ motion 用固定 20ms 步长
③ 同时读 ticker.deltaMS 与 model.update 实参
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
GROUP = 'touch_idle24'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13880
    prof = os.path.join(ROOT, '.diag', 's791_%d' % os.getpid())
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
    print('=' * 96)
    print('S791 曲线按哪个时间求值（dt 溯源）')
    print('=' * 96)

    print('\n[① vendor 源码：motion 时间累加处]')
    print('  ' + str(ev("""(()=>{try{
      const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
      if(!im) return 'no im';
      const o={};
      o.hasUpdate=typeof im.update==='function';
      /* motionManager.update 的源码片段（找 now / time 用法） */
      const mm=im.motionManager;
      o.mmUpdateSrc=String(mm&&mm.update||'').slice(0,500);
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 40))[:800])

    print('\n[② 运行时：motion 内部时间 vs 真实时间]')
    R = """(()=>{return new Promise(function(res){
      try{
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!mm){ res(JSON.stringify({err:'no mm'})); return; }
        /* 找 state 里与时间相关的字段 */
        const st=mm.state||{};
        const keys=Object.keys(st);
        const timeKeys=keys.filter(k=>/time|Time|duration|elapsed/i.test(k));
        const out={allKeys:keys, timeKeys:timeKeys, samples:[]};
        /* 读这些字段的当前值 */
        const read=function(){
          const o={};
          for(const k of timeKeys){
            try{ const v=st[k]; if(typeof v==='number') o[k]=+v.toFixed(4); }catch(e){}
          }
          try{ const cm=st._currentMotion; if(cm) o._cmFadeIn=cm._fadeInSeconds; }catch(e){}
          return o;
        };
        try{ mm.startMotion(%s,0,3); }catch(e){}
        const t0=performance.now();
        let n=0;
        const tick=function(){
          n++;
          const el=performance.now()-t0;
          out.samples.push({ms:Math.round(el), t:read()});
          if(el<6000){ requestAnimationFrame(tick); return; }
          res(JSON.stringify(out));
        };
        requestAnimationFrame(tick);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()""" % _j.dumps(GROUP)
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:300]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    print('  state 所有键: %s' % (d.get('allKeys') or []))
    print('  时间相关键: %s' % (d.get('timeKeys') or []))
    s = d.get('samples') or []
    if s and d.get('timeKeys'):
        k = d['timeKeys'][0]
        print('\n  采样（%s）:' % k)
        for x in s[::max(1, len(s) // 10)]:
            print('    +%-6s ms  %s' % (x['ms'], json.dumps(x.get('t'), ensure_ascii=False)[:160]))
        # 计算变化率
        vals = [(x['ms'], (x.get('t') or {}).get(k)) for x in s]
        vals = [(m, v) for m, v in vals if isinstance(v, (int, float))]
        if len(vals) >= 2:
            dms = vals[-1][0] - vals[0][0]
            dv = vals[-1][1] - vals[0][1]
            rate = (dv / (dms / 1000.0)) if dms else 0
            print('\n  ⇒ **%s 变化率 = %.4f / 真实秒**（应为 1.0 若按真实时间）' % (k, rate))
            print('     若 ≈ 0.067 (1/15) ⇒ 固定 20ms 步长')
            print('     若 ≈ 1.0 ⇒ 真实时间 ⇒ 曲线应准时')
    elif s:
        print('  ⚠️ 未观测到时间字段（timeKeys 为空）⇒ 需从 vendor 源码定位')

    print('\n[③ ticker 与 __l2SmoothShadow 的 dt 对照]')
    print('  ' + str(ev("""(()=>{try{
      const o={};
      try{
        const m=window.__l2ModelRef();
        let t=null;
        try{ t=(m&&m.parent&&m.parent.parent&&m.parent.parent.ticker)||null; }catch(e){}
        if(t){ o.tickerDeltaMS=t.deltaMS; o.tickerFPS=t.FPS; }
      }catch(e){ o.tickerErr=String(e.message); }
      const sh=window.__l2SmoothShadow||{};
      const k=Object.keys(sh)[0];
      if(k){ o.smoothDt=sh[k].dt; o.smoothRealDt=sh[k].realDt; o.smoothMode=sh[k].mode; }
      /* window.__l2LastModelDt（若产品暴露） */
      o.lastModelDt=window.__l2LastModelDt;
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:500])

    print('')
    print('=' * 96)
    print('⇒ 判据')
    print('  · 若②的变化率 ≈1.0 且③的 tickerDeltaMS ≈300 ⇒ motion 按真实时间 ⇒ 曲线应 4s 到 0')
    print('    ⇒ 而实测不到 ⇒ 说明**曲线求值后又被覆盖**（但 S789 已排除 pin）')
    print('    ⇒ 那就要查 stateApply / 其他写入源')
    print('  · 若②的变化率 ≈0.067 ⇒ **motion 时间用固定 20ms 步长** ⇒ 这是 S759 平滑层改动的副作用')
    print('    ⇒ 修法：只让**参数平滑**用固定步长，motion 时间用真实 dt')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())