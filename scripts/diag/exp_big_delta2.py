#!/usr/bin/env python3
"""S802 在**动作播放期间**验证大 delta 风险（S801 无区分力，作废）。

## S801 的缺陷（必须记录）
```
我 S801 测"喂 600000ms 大 delta 是否爆炸"，结论 ✅ 无 NaN/无超界
⇒ **但这个结论无效**，因为：
   ① 模型当时处于 **idle 静止**，参数全是 0（ParamAngleX/Breath/ButtHeart1 全 0）
      ⇒ **参数没在动 ⇒ 没有"被推动"的机会 ⇒ 测不出爆炸**
   ② `elapsedTime` 我读的是 `internalModel.elapsedTime`（undefined）
      ⇒ 它在 **Live2DModel 外层**（vendor: `update(dt){ this.deltaTime+=dt; this.elapsedTime+=dt }`）
      ⇒ 所以我根本不知道 delta 有没有生效
⇒ **判据：验证"大 delta 是否有害"必须在"参数正在变化"时做**
   （静止状态下喂什么 delta 都不会有症状 —— 这是典型的空判据）
```

## 本脚本的改进
```
① `elapsedTime` 从 **model 层**读（`window.__l2ModelRef()` 返回的 model.elapsedTime）
② **先播一个把参数推到非零的动作**（touch_idle11 把 ButtHeart1 推到 12）
③ 在**曲线正在推进中**喂大 delta
④ 判据：观察
   · 参数是否跳过中间值直接到末值（跳帧）
   · 是否出现 NaN / 超界
   · 物理参数（ParamAngleX/Y/Breath/BodyAngleZ）是否异常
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

    port = 14000
    prof = os.path.join(ROOT, '.diag', 's802_%d' % os.getpid())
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
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:280]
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
    print('S802 动作播放期间喂大 delta（S801 静止测试无区分力，已作废）')
    print('=' * 96)

    print('\n[① 确认 model 层字段位置]')
    print('  ' + str(ev("""(()=>{try{
      const m=window.__l2ModelRef&&window.__l2ModelRef();
      const im=m&&m.internalModel;
      const o={};
      o.modelHas_elapsed=(m&&typeof m.elapsedTime==='number');
      o.model_elapsed=(m&&typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):String(m&&m.elapsedTime);
      o.model_delta=(m&&typeof m.deltaTime==='number')?+m.deltaTime.toFixed(2):String(m&&m.deltaTime);
      o.imHas_elapsed=(im&&typeof im.elapsedTime==='number');
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:400])

    # ② 播动作 + 在推进中喂大 delta
    print('\n[② 播 touch_idle11（推参数到非零），推进中喂 600000ms）')
    R = """(()=>{return new Promise(function(res){
      try{
        const m=window.__l2ModelRef&&window.__l2ModelRef();
        const im=m&&m.internalModel;
        const TS=PIXI.Ticker&&PIXI.Ticker.shared;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const mm=im&&im.motionManager;
        if(!m||!im||!core||!mm||!TS){ res(JSON.stringify({err:'missing refs'})); return; }

        const names=['ParamAngleX','ParamAngleY','ParamBreath','ParamBodyAngleZ',
                     'ParamBreath2','ButtHeart1','ParamEyeLOpen','ParamEyeROpen'];
        const rd=function(){
          const o={};
          for(const n of names){
            try{ const i=core.getParameterIndex(n);
                 if(i>=0) o[n]=+core.getParameterValueByIndex(i).toFixed(4); }catch(e){}
          }
          return o;
        };
        const out={elBefore:null, elAfter:null, advanced:null,
                   before:null, steps:[], after:null, recovered:null};
        out.elBefore = (typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null;

        /* 先播动作把参数推起来 */
        try{ mm.startMotion('touch_idle11',0,3); }catch(e){ out.err0='play:'+e.message; }
        let n=0;
        const warm=function(){
          n++;
          if(n<6){ requestAnimationFrame(warm); return; }   /* 等几帧让它动起来 */
          out.before = rd();
          /* 此时参数应在变化中 ⇒ 喂大 delta */
          for(let k=0;k<5;k++){
            try{ TS.update(performance.now() + 600000 + k*1000); }
            catch(e){ out.steps.push({k:k, err:String(e&&e.message||e)}); continue; }
            const cur=rd();
            let nan=[], huge=[];
            for(const nm in cur){
              const v=cur[nm];
              if(typeof v!=='number' || !isFinite(v)) nan.push(nm+'='+v);
              else if(Math.abs(v)>1000) huge.push(nm+'='+v);
            }
            out.steps.push({k:k, nan:nan, huge:huge,
                            el:(typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null,
                            sample:cur});
          }
          out.elAfter = (typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null;
          out.advanced = (typeof out.elAfter==='number'&&typeof out.elBefore==='number')
                         ? +(out.elAfter-out.elBefore).toFixed(2) : null;
          out.after = rd();
          setTimeout(function(){
            out.recovered = rd();
            res(JSON.stringify(out));
          }, 2500);
        };
        requestAnimationFrame(warm);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()"""
    raw = ev(R, 100)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    if d.get('err0'):
        print('  ⚠️ play: %s' % d['err0'])
    print('  elapsedTime: %s → %s（前进 %s）'
          % (d.get('elBefore'), d.get('elAfter'), d.get('advanced')))
    print('  喂前: %s' % json.dumps(d.get('before'), ensure_ascii=False))
    for s in (d.get('steps') or []):
        flag = ''
        if s.get('nan'):
            flag = ' ❌ NaN: %s' % s['nan']
        elif s.get('huge'):
            flag = ' ⚠️ 超界: %s' % s['huge']
        if s.get('err'):
            flag = ' ❌ err: %s' % s['err']
        print('    #%s el=%-10s%s' % (s.get('k'), s.get('el'), flag))
    print('  喂后: %s' % json.dumps(d.get('after'), ensure_ascii=False))
    print('  2.5s 后: %s' % json.dumps(d.get('recovered'), ensure_ascii=False))

    print('')
    print('=' * 96)
    steps = d.get('steps') or []
    nan_any = any(s.get('nan') for s in steps)
    huge_any = any(s.get('huge') for s in steps)
    err_any = any(s.get('err') for s in steps)
    adv = d.get('advanced')
    if d.get('err'):
        print('⇒ 探针失败，需重跑')
    elif nan_any:
        print('⇒ ❌ **NaN ⇒ 物理爆炸** ⇒ 必须加回上限')
    elif err_any:
        print('⇒ ❌ **大 delta 抛异常** ⇒ 必须加回上限')
    elif huge_any:
        print('⇒ ⚠️ **参数超界 ⇒ 有副作用** ⇒ 需加回上限')
    else:
        print('⇒ ✅ 动作推进中喂 5×600000ms：无 NaN / 无超界 / 无异常')
        if isinstance(adv, (int, float)):
            print('   elapsedTime 前进 %.0f ms（说明大 delta 确实被吃进去了）' % adv)
        print('   ⇒ **在本模型上未观察到爆炸**')
        print('   ⚠️ 但"跳帧"是视觉现象，数值不崩 ≠ 用户不觉察')
        print('   ⇒ 仍建议按审核方案加有限上限（1000ms），成本低且保住保护')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())