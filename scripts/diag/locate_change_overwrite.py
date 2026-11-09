#!/usr/bin/env python3
"""S826 定位：change 写入后为什么最终 core=0（不是 7 也不是 2）。

## 已确认（S824/S825）
```
[①] touch_drag20 在 core 里：idx=22, val=12, min=0, max=12
[②] 该行 start_value=0, mode=1, range=[0,12], listener type=1
[③] 手动设 core=5 → 读 5 ✅ → 手动调 __l2ListenerApply(1,...) → applyRet=True
    cntDelta=1（通道被调用）→ **最终 core = 0**
⇒ 不是 7（相对正确）、不是 2（绝对错）、是 **0**
⇒ 说明：写入的 7 被**另一个源**抹成 0
```

## 三个候选（本脚本逐个排除）
```
(a) `commit` 的 cells 被清空后，core 回到 moc3 默认值 0
    ⇒ 若 paramExec.put 的 prio=30 被更高优先级（pin P_COSTUME=40）压住，
      且 pin 里没有该参数 ⇒ 那 core 会保留上帧值（不是 0）
    ⇒ 但若 model.loadParameters() 把 core 恢复成"帧初快照"，
      而快照里该参数是 0 ⇒ **会被抹成 0**
(b) stateApply / pins 层每帧写 0
(c) 我停 ticker 失败（tickerStopped=False）⇒ 产品每帧还在跑 ⇒ 我读到的 0 是产品重算的结果
    ⚠️ **这条最可疑**：S825 实测 tickerStopped=**False**
```

## 判据
```
① 必须先成功停掉产品驱动，否则读到的是"产品每帧重算后的值"，无法归因
② 停掉后：设 core=5 → 读 5 → 调 change → 读 ⇒ 若得 7 ⇒ 相对语义对，问题在"被覆盖"
③ 再恢复 ticker，观察 7 能存活几帧 ⇒ 量化"被覆盖的速度"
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

    port = 14340
    prof = os.path.join(ROOT, '.diag', 's826_%d' % os.getpid())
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
    print('=' * 96)
    print('S826 为什么 change 写入后最终 core=0')
    print('=' * 96)

    # ① 先确认 ticker 引用与能否停
    print('\n[① 找 app.ticker 并尝试停]')
    print('  ' + str(ev("""(()=>{try{
      const o={};
      const m=window.__l2ModelRef&&window.__l2ModelRef();
      o.hasModel=!!m;
      /* 逐层找 app */
      const cands={};
      try{ cands.viaParent = !!(m&&m.parent&&m.parent.parent&&m.parent.parent.ticker); }catch(e){ cands.viaParent='ERR'; }
      o.has_l2PixiApp = (typeof window.__l2PixiApp!=='undefined');
      o.has_l2App = (typeof window.__l2App!=='undefined');
      o.tickerStoppedFlag = window.__l2TickerStopped||false;
      /* 直接试停 */
      let stopped=false;
      try{
        if(m && m.parent && m.parent.parent && m.parent.parent.ticker){
          m.parent.parent.ticker.stop(); stopped=true;
        }
      }catch(e){}
      o.stoppedNow = stopped;
      if(stopped){
        /* 验证：读一次 ticker.started */
        try{ o.tickerStarted = m.parent.parent.ticker.started; }catch(e){}
      }
      return JSON.stringify(o);
    }catch(e){return 'EXC:'+e.message;}})()""", 30))[:600])

    # ② 停 ticker 后做隔离实验
    print('\n[② 停 ticker 后：设 core=5 → 调 change → 分帧读]')
    R = """(()=>{return new Promise(function(res){
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      (async()=>{
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        const m=window.__l2ModelRef&&window.__l2ModelRef();
        if(!c||!pe||!m) return res(JSON.stringify({err:'missing'}));
        const PID=%s;
        const ix=c.getParameterIndex(PID);
        const rd=()=>+c.getParameterValueByIndex(ix).toFixed(4);
        const out={trace:[]};
        /* 停 ticker */
        let tk=null;
        try{ tk = m.parent&&m.parent.parent&&m.parent.parent.ticker; }catch(e){}
        if(tk){ tk.stop(); }
        out.tickerStopped = !!(tk && !tk.started);
        await t(400);

        /* 手动 core=5 */
        c.setParameterValueByIndex(ix, 5); c.update();
        await t(200);
        out.set5 = rd();

        /* 调 change（mode=1, +2 ⇒ 相对应得 7） */
        const c0=Number(window.__l2ListenerApplied||0);
        const rr=window.__l2ListenerApply(1,{actionName:'touch_idle1',idle:null,draw:'',param:null});
        out.applyRet=rr; out.cntDelta=Number(window.__l2ListenerApplied||0)-c0;

        /* 立刻读（不等） */
        out.immediate = rd();
        /* 手动 commit 一次（模拟产品的每帧写） */
        try{ pe.commit(c); }catch(e){ out.commitErr=String(e&&e.message||e); }
        out.afterCommit = rd();
        /* 分 6 拍读，看是否衰减 */
        for(let k=0;k<6;k++){ await t(250); out.trace.push({ms:(k+1)*250, v:rd()}); }
        out.final = rd();

        if(tk){ tk.start(); }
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
    print('  手动 core=5 → %s' % d.get('set5'))
    print('  调 change: applyRet=%s cntDelta=%s' % (d.get('applyRet'), d.get('cntDelta')))
    print('  **立刻读**   = %s   ← 若=7 ⇒ 相对语义正确' % d.get('immediate'))
    print('  commit 后    = %s' % d.get('afterCommit'))
    if d.get('commitErr'):
        print('  commit 异常: %s' % d['commitErr'])
    print('  衰减轨迹: %s' % [x.get('v') for x in (d.get('trace') or [])])
    print('  final        = %s' % d.get('final'))

    print('')
    print('=' * 96)
    imm = d.get('immediate')
    s5 = d.get('set5')
    if isinstance(s5, (int, float)) and isinstance(imm, (int, float)):
        print('⇒ 判定（基线 %s）' % s5)
        if abs(float(imm) - (float(s5) + 2)) < 0.3:
            print('   ✅ **mode=1 相对语义正确**（%s + 2 = %s）' % (s5, imm))
            print('   ⇒ 那么 S824/S825 得到 0/2 的原因在**后续覆盖**')
            print('     看衰减轨迹: 若从 %s 掉到 0 ⇒ 有源每帧抹平' % imm)
        elif abs(float(imm) - 2) < 0.3:
            print('   ❌ **mode=1 被当成绝对**（基线 %s 却得 2）⇒ 真产品缺陷' % s5)
        elif abs(float(imm)) < 0.3:
            print('   ⚠️ 立刻读就是 0 ⇒ **写入没生效**（put 被拒/被立即覆盖）')
        else:
            print('   ⚠️ 不符合任一预期：%s → %s' % (s5, imm))
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())