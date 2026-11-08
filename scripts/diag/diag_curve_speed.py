#!/usr/bin/env python3
"""S777 查「曲线播放慢 5.4 倍」的根因：model.update 的 dt 来源。

## 为什么必须查（S775 实测）
```
曲线 touch_idle24 · ButtHeart1 声明 Duration = **4.0 秒**
实测：12 → 0.9 用了 **20.03 秒**
⇒ 慢 **5.4 倍**

候选解释：
  (a) 曲线按**真实时间**求值，而渲染帧率 3.3Hz ⇒ 应无偏差 ⇒ 实测有偏差 ⇒ 排除
  (b) 曲线按 `model.update(dt)` 的 dt 求值，而 dt 被固定步长影响
      ⇒ 若 dt = 20ms/帧 而真实帧间隔 = 300ms ⇒ 慢 **15 倍**
      ⇒ 实测 5.4 倍 ⇒ **不是纯固定步长**
  (c) 中间态：motion 的时间用真实 dt，而参数平滑用固定 dt ⇒ 混合效应
  (d) fadeIn/fadeOut 或 motionManager 的某个时间约束在起作用
```

## 本脚本
```
① 读页面里 model.update 的调用点，看 dt 是什么（真实 or 固定）
② 实测：同一段曲线在不同 frame 间隔下的推进速度
   ⇒ 若"每帧推进固定量" ⇒ 固定步长
   ⇒ 若"每帧推进 ∝ 真实间隔" ⇒ 真实时间
③ 打印 motionManager 内部的 currentTime / motion 状态（若可读）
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13780
    prof = os.path.join(ROOT, '.diag', 's777_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('=' * 98)
    print('S777 查「曲线慢 5.4 倍」的根因：model.update 的 dt 来源')
    print('=' * 98)

    print('\n[① 页面里 model.update 的调用点（源码级）]')
    r = ev("""(()=>{try{
      const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
      if(!im) return 'no im';
      const out={};
      /* update 的签名与 dt 用法 */
      out.updateSrc=String(im.update||'').slice(0,600);
      /* 是否有 saveParameters/loadParameters（三值模型标志） */
      out.hasSave=typeof im.saveParameters==='function';
      out.hasLoad=typeof im.loadParameters==='function';
      /* motionManager 内部时间字段 */
      const mm=im.motionManager;
      out.mmKeys=mm?Object.keys(mm):null;
      out.stateKeys=(mm&&mm.state)?Object.keys(mm.state):null;
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 40)
    print('  %s' % str(r)[:700])

    print('\n[② 用 ticker 的 deltaMS 判断 dt 来源]')
    r2 = ev("""(()=>{try{
      const app=window.__l2App||window.PIXI&&window.__l2PixiApp;
      const tk=(window.__l2ModelRef&&window.__l2ModelRef().internalModel||{});
      /* 直接从 PIXI ticker 读 */
      let t=null;
      try{
        const m=window.__l2ModelRef();
        t=(m&&m.parent&&m.parent.parent&&m.parent.parent.ticker)||null;
      }catch(e){}
      const out={};
      if(t){ out.deltaMS=t.deltaMS; out.FPS=t.FPS; out.elapsedMS=t.elapsedMS; }
      /* 读我们的平滑影子层的 realDt（它记录了真实帧间隔） */
      const sh=window.__l2SmoothShadow||{};
      const k=Object.keys(sh)[0];
      if(k){ out.smoothRealDt=sh[k].realDt; out.smoothDt=sh[k].dt; out.smoothMode=sh[k].mode; }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 30)
    print('  %s' % str(r2)[:400])

    print('\n[③ 关键判据：同一曲线在两个不同窗口下的推进速率]')
    print('    若"每帧推进固定量" ⇒ 固定步长；若"∝ 真实间隔" ⇒ 真实时间')
    r3 = ev("""(()=>{return new Promise(function(res){
      try{
        const P=%s;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!core||!mm){res(JSON.stringify({err:'no core/mm'}));return;}
        const ix=core.getParameterIndex(P);
        const rd=function(){try{return +core.getParameterValueByIndex(ix).toFixed(4);}catch(e){return null;}};
        const out={runs:[]};
        /* 先推到 12 */
        try{ mm.startMotion('touch_idle11',0,3); }catch(e){}
        let t0=performance.now();
        const warm=function(){
          if(performance.now()-t0<4000){requestAnimationFrame(warm);return;}
          /* 两轮：各 5 秒，记录 (帧数, 起始值, 结束值) */
          let run=0;
          const doRun=function(){
            try{ mm.startMotion('touch_idle24',0,3); }catch(e){}
            const vs=[]; let frames=0; const st=performance.now();
            const tick=function(){
              const el=performance.now()-st;
              vs.push({ms:Math.round(el), v:rd()});
              frames++;
              if(el<5000){requestAnimationFrame(tick);return;}
              out.runs.push({frames:frames, ms:Math.round(el),
                             v0:vs[0]&&vs[0].v, vN:vs[vs.length-1]&&vs[vs.length-1].v});
              run++;
              if(run<2){ doRun(); } else { res(JSON.stringify(out)); }
            };
            requestAnimationFrame(tick);
          };
          doRun();
        };
        requestAnimationFrame(warm);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()""" % _j.dumps(PARAM), 60)

    try:
        d3 = json.loads(r3) if isinstance(r3, str) else {}
    except Exception:
        print('  解析失败:', str(r3)[:300])
        d3 = {}
    if d3.get('err'):
        print('  ⚠️ %s' % d3['err'])
    runs = d3.get('runs') or []
    for i, x in enumerate(runs):
        v0, vN = x.get('v0'), x.get('vN')
        drop = None if (v0 is None or vN is None) else (v0 - vN)
        print('  run%d: %d 帧 / %s ms   v %s → %s   降幅 %s  ⇒ %.4f/帧  %.4f/s'
              % (i + 1, x.get('frames') or 0, x.get('ms'), v0, vN,
                 (('%.3f' % drop) if drop is not None else '?'),
                 (drop / x['frames']) if (drop is not None and x.get('frames')) else 0,
                 (drop / (x['ms'] / 1000.0)) if (drop is not None and x.get('ms')) else 0))

    print('')
    print('=' * 98)
    print('⇒ 判据')
    print('   · 若两轮的「每帧降幅」接近 ⇒ **固定步长**（与帧率无关）')
    print('   · 若两轮的「每秒降幅」接近 ⇒ **真实时间**（与帧率无关）')
    print('   曲线声明：12 / 4.0s = 3.0 单位/秒 或 12/13帧 ≈ 0.92 单位/帧(3.3Hz)')
    print('=' * 98)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())