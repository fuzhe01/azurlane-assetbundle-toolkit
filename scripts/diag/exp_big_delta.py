#!/usr/bin/env python3
"""S801 验证「拆掉 PIXI 上限保护」是否会后台切回跳帧/爆炸（审核 P0）。

## 审核的担忧（成立，必须验）
```
我 S794 把 `Ticker.shared.minFPS=0` ⇒ `_maxElapsedMS = Infinity`
⇒ **完全没有上限**
⇒ 若用户切到后台标签页 10 分钟再切回：
   rAF 恢复时 delta 可能是 **几十万~几百万 ms**
   ⇒ Live2D `elapsedTime += dt` ⇒ **瞬间推进巨量时间**
   ⇒ 后果 A：动作曲线瞬间跳到末帧（看起来"动作消失了"）
   ⇒ 后果 B：`_render` 拿到的 deltaTime 巨大 ⇒ **物理/呼吸可能爆炸**
   ⇒ **这正是 PIXI 设 100ms 的初衷**

⇒ 我把"保护"完全拆掉了 ⇒ 从"<10fps 变慢"变成"后台切回时跳帧/爆炸"
⇒ **这是本次唯一有回归风险的改动**
```

## 本脚本的三个验证（审核给的判据 ①②③）
```
① 模拟大 delta：手动调用 `_TS.update(performance.now() + 600000)` 一次
   ⇒ 观察模型是否跳帧/参数是否爆到越界
② 检查 Live2D 的物理/呼吸是否异常（参数是否超出 range、是否有 NaN）
③ 若崩 ⇒ 记录具体症状 ⇒ 决定是否改「Ticker 不限速 + Live2D 自己钳 1000ms」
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

    port = 13980
    prof = os.path.join(ROOT, '.diag', 's801_%d' % os.getpid())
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
    print('S801 验证：拆掉 PIXI 上限保护后，大 delta 是否跳帧/爆炸')
    print('=' * 96)

    # ① 先看当前状态
    print('\n[① 当前 Ticker 与模型状态]')
    print('  ' + str(ev("""(()=>{try{
      const TS=PIXI.Ticker&&PIXI.Ticker.shared;
      const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
      const o={};
      o.maxElapsed=String(TS?TS._maxElapsedMS:'NA');
      o.isInf=(TS&&TS._maxElapsedMS===Infinity);
      o.deltaMS=TS?TS.deltaMS:null;
      o.elapsedTime=(im&&typeof im.elapsedTime==='number')?+im.elapsedTime.toFixed(2):null;
      o.deltaTimeAccum=(im&&typeof im.deltaTime==='number')?+im.deltaTime.toFixed(2):null;
      /* 采样几个关键参数（含可能被物理驱动的） */
      const core=window.__l2CoreRef();
      if(core){
        const names=['ParamAngleX','ParamAngleY','ParamBreath','ParamBodyAngleZ',
                     'ParamBreath2','ButtHeart1'];
        o.params={};
        for(const n of names){
          try{ const i=core.getParameterIndex(n);
               if(i>=0) o.params[n]=+core.getParameterValueByIndex(i).toFixed(4); }catch(e){}
        }
      }
      return JSON.stringify(o);
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:800])

    # ② 模拟大 delta（后台切回场景）
    print('\n[② 模拟后台切回：手动喂一个大 delta]')
    print('  （判据：模型参数不应出现 NaN / 不应越出 range；elapsedTime 会前进但不应崩）')
    R = """(()=>{return new Promise(function(res){
      try{
        const TS=PIXI.Ticker&&PIXI.Ticker.shared;
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        if(!TS||!im||!core){ res(JSON.stringify({err:'no TS/im/core'})); return; }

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
        const el0=(typeof im.elapsedTime==='number')?+im.elapsedTime.toFixed(2):0;
        const before=rd();
        const out={elapsedBefore:el0, before:before, steps:[]};

        /* 喂 5 次大 delta（模拟 10 分钟后台切回：600000ms 分 5 次） */
        for(let k=0;k<5;k++){
          const bigNow = performance.now();   /* 故意不前进 */
          try{
            /* 直接调 Ticker.update 传一个很大的时间戳 */
            TS.update(bigNow + 600000 + k*1000);
          }catch(e){ out.steps.push({k:k, err:String(e&&e.message||e)}); continue; }
          const cur=rd();
          /* 检查 NaN / 异常 */
          let nan=[], huge=[];
          for(const n in cur){
            const v=cur[n];
            if(typeof v!=='number' || !isFinite(v)) nan.push(n+'='+v);
            else if(Math.abs(v)>1000) huge.push(n+'='+v);
          }
          out.steps.push({k:k, el:(typeof im.elapsedTime==='number')?+im.elapsedTime.toFixed(2):null,
                          nan:nan, huge:huge, sample:cur});
        }
        out.elapsedAfter=(typeof im.elapsedTime==='number')?+im.elapsedTime.toFixed(2):null;
        out.after=rd();
        out.advanced=(typeof out.elapsedAfter==='number'&&typeof out.elapsedBefore==='number')?+(out.elapsedAfter-out.elapsedBefore).toFixed(2):null;
        /* 等 2 秒看是否恢复 */
        setTimeout(function(){
          out.recoveredAt=(typeof im.elapsedTime==='number')?+im.elapsedTime.toFixed(2):null;
          out.recoveredParams=rd();
          res(JSON.stringify(out));
        }, 2000);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()"""
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400])
        d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    print('  elapsedTime: %s → %s（前进 %s ms）'
          % (d.get('elapsedBefore'), d.get('elapsedAfter'), d.get('advanced')))
    print('  before: %s' % json.dumps(d.get('before'), ensure_ascii=False))
    for s in (d.get('steps') or []):
        flag = ''
        if s.get('nan'):
            flag = ' ❌ NaN: %s' % s['nan']
        elif s.get('huge'):
            flag = ' ⚠️ 超界: %s' % s['huge']
        print('    喂大delta #%s: elapsed=%-10s%s'
              % (s.get('k'), s.get('el'), flag))
        if s.get('err'):
            print('      err=%s' % s['err'])
    print('  after: %s' % json.dumps(d.get('after'), ensure_ascii=False))
    print('  2 秒后恢复: elapsed=%s params=%s'
          % (d.get('recoveredAt'),
             json.dumps(d.get('recoveredParams'), ensure_ascii=False)))

    # ③ 判定
    print('')
    print('=' * 96)
    nan_any = any(s.get('nan') for s in (d.get('steps') or []))
    huge_any = any(s.get('huge') for s in (d.get('steps') or []))
    err_any = any(s.get('err') for s in (d.get('steps') or []))
    if d.get('err'):
        print('⇒ 探针自身失败，需重跑')
    elif nan_any:
        print('⇒ ❌ **出现 NaN ⇒ 物理/呼吸确实爆炸** ⇒ 必须加回上限（审核对）')
    elif err_any:
        print('⇒ ❌ **喂大 delta 抛异常 ⇒ 必须加回上限**')
    elif huge_any:
        print('⇒ ⚠️ **参数超界（>1000）⇒ 有大 delta 副作用**（需进一步看是哪些参数）')
    else:
        print('⇒ ✅ **喂 5 次 600000ms 大 delta 后无 NaN、无超界、无异常**')
        print('   ⇒ Infinity 拆掉保护在本模型上未产生爆炸')
        print('   ⚠️ 但这不能证明"后台切回不跳帧"（跳帧是视觉，不是数值）')
        print('   ⇒ 建议仍按审核方案加一个有限上限（1000ms）更稳妥')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())