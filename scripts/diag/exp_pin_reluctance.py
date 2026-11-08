#!/usr/bin/env python3
"""S789 第 15 步真因判定：pin 让路？还是别的原因（审核三条判据）。

## 🔴 我上一轮的解释已被证伪（必须先记录）
```
我说：「前一条 touch_idle11（12.5s）未播完就切 ⇒ fadeIn 稀释 ⇒ 需 45 秒」
审核逐字核实：
  touch_idle11  {"Duration":12.5,"FadeInTime":0.0,"FadeOutTime":0.0}
  touch_idle24  {"Duration":4.0, "FadeInTime":0.0,"FadeOutTime":0.0}
  idle          {"Duration":8.0, "FadeInTime":0.0,"FadeOutTime":0.0}
vendor 逻辑：
  this._fadeInSeconds = fadeInSeconds < 0 ? 1 : fadeInSeconds;   // (0<0?1:0) = 0
  const fadeIn = this._fadeInSeconds == 0 ? 1 : getEasingSine(...);  // = 1
⇒ **FadeInTime=0 ⇒ fadeIn=1 ⇒ 完全没有稀释**
⇒ **我的解释作废**（我已在上面离线核实 Meta，确认都是 0.0）
```

## 审核给的三条判据（本脚本实现）
```
① 播 touch_idle24 前把 actionStatePins['ougen_8']['ButtHeart1'] **手动删掉**
   ⇒ 若 4 秒内到 0 ⇒ 确认是 pin 拖慢
   ⇒ 若仍需很久 ⇒ 别的原因
② 读 `__l2CurveNatureOf('touch_idle24','ButtHeart1','ougen_8')`
   ⇒ 'anim' ⇒ 三分门应让路
③ 读 `__l2PinsSkipByCurve` 计数增量
   ⇒ 增长 ⇒ 门进了（但让路力度可能不够）
   ⇒ 不增长 ⇒ 门根本没进
```
⚠️ ②③ 的出口名先探测存在性；不存在则改用可得替代并**明确标注"未观测到"**（不读成"不存在"）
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

    port = 13860
    prof = os.path.join(ROOT, '.diag', 's789_%d' % os.getpid())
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
    # S790 WS 断连保护：每次 ev 都可能因标签页被关而抛 ConnectionReset
    #   ⇒ 用 _safe_ev 包一层；连续失败则判探针故障（rc=2），不硬崩
    _fails = [0]

    def _safe_ev(expr, t=180):
        try:
            return ev(expr, t)
        except Exception as e:
            _fails[0] += 1
            print('  [WS断连 #%d] %s' % (_fails[0], str(e)[:60]))
            return 'WS_ERR'

    for _ in range(160):
        time.sleep(0.7)
        r = _safe_ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20)
        if r is True:
            break
        if _fails[0] >= 5:
            print('⇒ 探针故障：连续 5 次 WS 断连（rc=2，非产品）')
            ws.close(); CT.kill_tree(proc.pid, profile=prof)
            return 2
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S789 第 15 步真因判定（审核三判据）')
    print('=' * 96)

    # ① 出口存在性（"未观测到" ≠ "不存在"）
    print('\n[① 出口存在性探测]')
    print('  ' + str(_safe_ev("""(()=>{try{
      const names=['__l2CurveNatureOf','__l2PinsSkipByCurve','__actionStatePinsByModel',
                   '__l2PinsOf','__l2play','__l2Rows'];
      const o={};
      for(const n of names){ o[n]=typeof window[n]; }
      /* pins 容器的形态 */
      const ap=window.__actionStatePinsByModel;
      if(ap && typeof ap==='object'){
        o.pinModels=Object.keys(ap).slice(0,6);
        o.pinOugen=ap['ougen_8']?Object.keys(ap['ougen_8']).slice(0,10):null;
      }
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:700])

    # ② 三分门判定
    print('\n[② 三分门：curve_nature 是否 anim]')
    print('  ' + str(_safe_ev("""(()=>{try{
      const o={};
      if(typeof window.__l2CurveNatureOf==='function'){
        o.nature=window.__l2CurveNatureOf(%s,%s,%s);
      } else {
        /* 替代：直接从 curve_nature 表读（若产品有暴露） */
        o.nature='NOT_OBSERVED(__l2CurveNatureOf 不存在)';
      }
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()"""
             % (_j.dumps(GROUP), _j.dumps(PARAM), _j.dumps(MODEL)), 30))[:400])

    # ③ 基线：先播 touch_idle11 推到 12，再播 touch_idle24，看 6 秒内是否到 0（A 组）
    RUNNER = """(opts)=>{return new Promise(function(res){
      const P=opts.param, G=opts.group, WARM=opts.warm||'touch_idle11';
      try{
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!core||!mm){res(JSON.stringify({err:'no core/mm'}));return;}
        const ix=core.getParameterIndex(P);
        const rd=function(){try{return +core.getParameterValueByIndex(ix).toFixed(4);}catch(e){return null;}};
        const grp=function(){try{return String((mm.state&&mm.state.currentGroup)||'');}catch(e){return '?';}};
        const out={samples:[], cleared:null, skipBefore:null, skipAfter:null};
        try{
          const f=window.__l2PinsSkipByCurve;
          /* 可能是对象或函数 */
          if(typeof f==='function'){ out.skipBefore=f(); }
          else if(f&&typeof f==='object'){ out.skipBefore=JSON.parse(JSON.stringify(f)); }
        }catch(e){ out.skipBefore='ERR'; }
        /* 清 pin */
        if(opts.clearPin){
          try{
            const ap=window.__actionStatePinsByModel;
            if(ap && ap[opts.model] && (opts.param in ap[opts.model])){
              out.cleared = ap[opts.model][opts.param];
              delete ap[opts.model][opts.param];
            } else { out.cleared='not-present'; }
          }catch(e){ out.cleared='ERR:'+e.message; }
        }
        /* 先 warm 推到 12 */
        try{ mm.startMotion(WARM,0,3); }catch(e){}
        let t0=performance.now();
        const w=function(){
          if(performance.now()-t0 < 4000){ requestAnimationFrame(w); return; }
          out.pre=rd();
          try{ mm.startMotion(G,0,3); }catch(e){}
          t0=performance.now();
          const tick=function(){
            const el=Math.round(performance.now()-t0);
            out.samples.push({ms:el, v:rd(), g:grp()});
            if(el<8000){ requestAnimationFrame(tick); return; }
            try{
              const f2=window.__l2PinsSkipByCurve;
              if(typeof f2==='function'){ out.skipAfter=f2(); }
              else if(f2&&typeof f2==='object'){ out.skipAfter=JSON.parse(JSON.stringify(f2)); }
            }catch(e){ out.skipAfter='ERR'; }
            res(JSON.stringify(out));
          };
          requestAnimationFrame(tick);
        };
        requestAnimationFrame(w);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });}"""

    def run_case(label, clear_pin):
        expr = "(%s)({param:%s,group:%s,model:%s,clearPin:%s})" % (
            RUNNER, _j.dumps(PARAM), _j.dumps(GROUP), _j.dumps(MODEL),
            'true' if clear_pin else 'false')
        raw = _safe_ev(expr, 120)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            print('  [%s] 解析失败: %s' % (label, str(raw)[:200]))
            return {}
        s = [x for x in (d.get('samples') or []) if x.get('v') is not None]
        print('\n[%s]  clearPin=%s  cleared=%s  pre=%s'
              % (label, clear_pin, d.get('cleared'), d.get('pre')))
        if s:
            span = max(1, len(s) // 10)
            print('  轨迹(抽10): %s' % [x['v'] for x in s[::span]][:12])
            vs = [x['v'] for x in s]
            # 首次 <=0.05 的时刻
            t0 = next((x['ms'] for x in s if abs(x['v']) <= 0.05), None)
            print('  首=%s 最小=%s 末=%s  **首次|v|<=0.05 的时刻=%sms**'
                  % (vs[0], min(vs), vs[-1], t0))
            d['_t_zero'] = t0
        print('  skipBefore=%s' % json.dumps(d.get('skipBefore'), ensure_ascii=False)[:200])
        print('  skipAfter =%s' % json.dumps(d.get('skipAfter'), ensure_ascii=False)[:200])
        return d

    # A 组：pin 保持（现状）
    da = run_case('A 保持 pin（现状）', False)
    time.sleep(2.0)
    # B 组：手动清 pin
    db = run_case('B 手动清 pin', True)

    print('')
    print('=' * 96)
    print('⇒ 判定（审核三判据合成）')
    print('=' * 96)
    ta, tb = da.get('_t_zero'), db.get('_t_zero')

    def fmt(x):
        return ('%sms' % x) if isinstance(x, (int, float)) else '未在 8s 内到 0'

    print('  A（保持 pin）首次到 0: %s' % fmt(ta))
    print('  B（清 pin）  首次到 0: %s' % fmt(tb))
    print('')
    if isinstance(ta, (int, float)) and ta <= 6000:
        print('  ⇒ ✅ **8 秒内 A 组就到 0** ⇒ 与 45 秒那次不同')
        print('     ⇒ 说明 45 秒是**起点/pin 状态**差异，不是稳定的产品行为')
    elif isinstance(tb, (int, float)) and tb <= 6000 and not isinstance(ta, (int, float)):
        print('  ⇒ ✅ **pin 确认拖慢**：清 pin 后 6 秒内到 0，不清则 8 秒内到不了')
        print('     ⇒ 审核"pin 让路不彻底"的机制判断**成立**')
    elif isinstance(ta, (int, float)) and isinstance(tb, (int, float)):
        print('  ⇒ 两者都能到 0：A=%s B=%s ⇒ 差值 %sms'
              % (ta, tb, abs(ta - tb) if isinstance(ta, (int, float)) and isinstance(tb, (int, float)) else '?'))
        if abs(ta - tb) > 1500:
            print('     ⇒ **pin 有影响但不完全阻塞**')
        else:
            print('     ⇒ **pin 影响很小** ⇒ 45 秒另有所因')
    else:
        print('  ⇒ ⚠️ 两组都没在 8 秒内到 0 ⇒ **不是 pin 单独造成的**')
        print('     ⇒ 需查：曲线是否真的按 Duration 推进（读 motionManager 的内部时间）')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())