#!/usr/bin/env python3
"""S825 定位 `mode=1`（相对）为什么得到 2 而不是 12/14。

## 已确认事实（S823b/S824 实测）
```
真源 row 20220406（tianlangxing_5）：
  parameter=touch_drag20  range=[0,12]  mode=1(相对)  start_value=0
  change = [[1, ["touch_idle1",...], **2**], ...]
  touch_idle1 里**没有** touch_drag20 曲线
  idle / idle10 以**常量 12** 驱动它

实测（播 touch_idle1）：
  before=12 → after=**2**，actionPin=2
  cntDelta=1（change 通道确实被调用了）
⇒ `2` 恰好等于 change 里的 val（2），而不是 clamp(12+2)=12
⇒ **说明 mode=1 分支里 `cur` 读到的是 0**（0+2=2）
```

## 本脚本要回答的唯一问题
```
`_listenerApplyFor` 里 L2947-2948：
    let cur=(typeof r.start_value==='number')? r.start_value : 0;
    try{ if(coreL){ ... cur = coreL.getParameterValueByIndex(i) } }catch(e){}
    v = cur + val;
⇒ **`cur` 究竟是 start_value=0，还是 core 里的实时值？**
  · 若 coreL 为 null 或抛异常 ⇒ 静默回退到 start_value=0 ⇒ **v = 0 + 2 = 2** ✅ 符合实测
  · 若 coreL 正常 ⇒ v = 12 + 2 = 14 → clamp 12 ⇒ 不符

## 判据（三条，逐条实测）
```
① 在页面里单独测：coreL = __l2ParamExecRef() 能否取到 core？
   注意 L2836: `const execL = window.__l2ParamExecRef() ...` 取的是 **paramExec 对象**
   而 L2948 用的是 `coreL` —— 查 coreL 怎么来的
② 若 coreL 来自 `__l2CoreRef()`，测 getParameterIndex('touch_drag20') 是否 >= 0
③ 直接量：手动构造一次 change 调用，前后读 core，看 v 是不是 0+2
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
MODEL = 'tianlangxing_5'
PARAM = 'touch_drag20'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14320
    prof = os.path.join(ROOT, '.diag', 's825_%d' % os.getpid())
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
                    return 'EXC:' + str(d.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(7.0)

    print('')
    print('=' * 94)
    print('S825 定位 mode=1 的 cur 基准（%s / %s）' % (MODEL, PARAM))
    print('=' * 94)

    print('\n[① 该参数在 core 里的实际值域与当前值]')
    print('  ' + str(ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const i=c.getParameterIndex(%s);
      if(i<0) return JSON.stringify({err:'NOT_FOUND'});
      return JSON.stringify({idx:i,
        val:+c.getParameterValueByIndex(i).toFixed(4),
        min:c.getParameterMinimumValue(i), max:c.getParameterMaximumValue(i),
        def:c.getParameterDefaultValue(i)});
    }catch(e){return 'EXC:'+e.message;}})()""" % _j.dumps(PARAM), 25))[:300])

    print('\n[② 该行的 start_value（mode=1 的回退基准）]')
    print('  ' + str(ev("""(()=>{try{
      const rs=window.__l2Rows?window.__l2Rows():[];
      const hit=(rs||[]).filter(x=>String(x.param)===%s);
      return JSON.stringify(hit.slice(0,2).map(x=>({
        param:x.param, start_value:x.start_value, mode:x.mode,
        range:x.range, listener:x.listener_data? x.listener_data.type : null})));
    }catch(e){return 'EXC:'+e.message;}})()""" % _j.dumps(PARAM), 25))[:500])

    print('\n[③ 直接量：设 core=5 后手动调 change，看结果（相对应=7）]')
    R = """(()=>{return new Promise(function(res){
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      (async()=>{
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        if(!c||!pe) return res(JSON.stringify({err:'missing'}));
        const PID=%s;
        const ix=c.getParameterIndex(PID);
        const rd=()=>+c.getParameterValueByIndex(ix).toFixed(4);
        const out={};
        /* 停掉产品的每帧驱动，避免被覆盖：停 app ticker */
        let app=null;
        try{ const m=window.__l2ModelRef(); app=m&&m.parent&&m.parent.parent; }catch(e){}
        const stopped = !!(app&&app.ticker);
        if(stopped){ app.ticker.stop(); }
        out.tickerStopped = stopped;
        await t(300);
        /* 手动写 core = 5（绕过 paramExec，直接写） */
        c.setParameterValueByIndex(ix, 5);
        await t(200);
        out.coreAfterSet5 = rd();
        /* 手动调 change 通道（mode=1, +2） */
        const c0=Number(window.__l2ListenerApplied||0);
        const rr = window.__l2ListenerApply(1, {actionName:'touch_idle1', idle:null, draw:'', param:null});
        out.applyRet=rr;
        out.cntDelta=Number(window.__l2ListenerApplied||0)-c0;
        await t(400);
        out.coreAfterApply = rd();
        out.verdict = 'coreBefore='+out.coreAfterSet5+' +2 => expect '
                    + (Number(out.coreAfterSet5)+2) + ' actual=' + out.coreAfterApply;
        if(stopped){ app.ticker.start(); }
        res(JSON.stringify(out));
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
      })();
    });})()""" % _j.dumps(PARAM)
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    print('  tickerStopped=%s' % d.get('tickerStopped'))
    print('  手动设 core=5 后读到 = %s' % d.get('coreAfterSet5'))
    print('  调 change 后 applyRet=%s  cntDelta=%s  core=%s'
          % (d.get('applyRet'), d.get('cntDelta'), d.get('coreAfterApply')))
    print('  ⇒ %s' % d.get('verdict'))

    print('')
    print('=' * 94)
    v = d.get('verdict') or ''
    cb = d.get('coreAfterSet5')
    ca = d.get('coreAfterApply')
    if isinstance(cb, (int, float)) and isinstance(ca, (int, float)):
        if abs(float(ca) - (float(cb) + 2)) < 0.3:
            print('⇒ ✅ **mode=1 相对语义正确**（%s + 2 = %s）' % (cb, ca))
            print('   ⇒ 那么 S824 里得到 2 是因为**调用瞬间 core 恰好是 0**')
            print('     ⇒ 真源用的是 parameterTargetValue（目标值），不是 core 渲染值')
            print('     ⇒ **产品用 core 当基线 ⇒ 在该参数不被曲线驱动的组里会算错**')
            print('     ⇒ 这是**真产品缺陷**（应改为用 target 或 start_value 语义）')
        elif abs(float(ca) - 2) < 0.3:
            print('⇒ ❌ **mode=1 被当成绝对**：core=%s 却得到 2（应 %s）'
                  % (cb, float(cb) + 2))
            print('   ⇒ 真产品缺陷（相对/绝对语义错）')
        else:
            print('⇒ ⚠️ 两者都不符：core=%s → %s' % (cb, ca))
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())