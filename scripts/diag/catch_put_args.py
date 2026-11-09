#!/usr/bin/env python3
"""S828 定位：`cur` 到底读到什么（导致 v=0）。

## 已确认链条
```
S827 实测：cells 内容（apply 后）= {"val": **0**, "prio": 30, "blend": 0}
  ⇒ put 写进去的值就是 0（不是 commit 写成 0）

代码路径（_listenerApplyFor）：
  L2947  let cur = r.start_value (0)
  L2948  try{ if(coreL){ cur = coreL.getParameterValueByIndex(i) } }catch(e){}
  L2949  v = cur + val          ← val = 2
  L2953  if(fixL) v = fixL(v, r)
  L2986  execL.put(tgt, v, 30)
⇒ v=0 ⇒ **cur 必然是 -2**（-2+2=0）或 **cur=0 且 val 被当 0**
  而 `_relFix` 对 -2：dd=0 不归零 → abs(-2)=2 → clamp=2（不是 0）
⇒ 所以 **val 可能不是 2**，或者 **tgt 不是 touch_drag20**（写到别的参数了）
```

## 三个候选（本脚本直接测）
```
(a) `val` 不是 2（读到的 change 条目不同）
(b) `tgt` 不是 touch_drag20（state_sets 兜底取到了别的键）
   ⚠️ 该行 state_sets 有 5 个键：touch_drag10/11/12/idle12/drag19
      ⇒ **S813 的遍历键+norm 比较可能取到了错误的键！**
(c) `cur` 读成 -2
```

## 判据
```
拦截 execL.put，记录 (tgt, v, prio) —— 直接看它被调用时传了什么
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14380
    prof = os.path.join(ROOT, '.diag', 's828_%d' % os.getpid())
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
    print('S828 拦截 execL.put，看它被调用时传了什么')
    print('=' * 96)

    R = """(()=>{return new Promise(function(res){
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      (async()=>{
      try{
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        if(!pe||!c) return res(JSON.stringify({err:'missing'}));
        const out={calls:[]};
        /* 包装 put，记录全部调用 */
        const _put=pe.put.bind(pe);
        pe.put=function(pid,v,prio,blend,delayMs){
          out.calls.push({pid:String(pid), v:(typeof v==='number')?+v.toFixed(4):String(v),
                          prio:prio, blend:blend});
          return _put(pid,v,prio,blend,delayMs);
        };
        /* 读该模型所有 listener 行的 change，离线复算期望 */
        const rows=(window.__l2Rows?window.__l2Rows():[])||[];
        const norm=s=>String(s).toLowerCase().replace(/_/g,'');
        const details=[];
        for(const r of rows){
          if(!r||!r.listener_data) continue;
          const ld=r.listener_data;
          if(Number(ld.type)!==1) continue;
          for(const ent of ld.change||[]){
            if(!Array.isArray(ent)||ent.length<3) continue;
            const mode=ent[0],names=ent[1]||[],val=ent[2];
            const nm=names.map(x=>norm(x));
            if(nm.indexOf(norm('touch_idle1'))<0) continue;
            details.push({rowParam:r.param, mode:mode, val:val,
                          start_value:r.start_value, range:r.range,
                          range_abs:r.range_abs, drag_direct:r.drag_direct,
                          state_sets:r.state_sets?Object.keys(r.state_sets).slice(0,6):null});
          }
        }
        out.offlineDetails=details;

        /* 手动调通道 1（先设 core 已知值） */
        const ix=c.getParameterIndex('touch_drag20');
        if(ix>=0){ c.setParameterValueByIndex(ix,5); c.update(); }
        out.coreSet5 = (ix>=0)? +c.getParameterValueByIndex(ix).toFixed(4) : null;
        out.coreBeforeApply = out.coreSet5;

        const rr=window.__l2ListenerApply(1,{actionName:'touch_idle1',idle:null,draw:'',param:null});
        out.applyRet=rr;
        await t(200);
        out.coreAfterApply = (ix>=0)? +c.getParameterValueByIndex(ix).toFixed(4) : null;

        /* 还原 */
        pe.put=_put;
        res(JSON.stringify(out));
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
      })();
    });})()"""
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])

    print('\n[① 离线复算：哪些 change 条目命中 touch_idle1（type=1）]')
    for x in (d.get('offlineDetails') or []):
        print('  rowParam=%r mode=%s val=%r start_value=%r'
              % (x.get('rowParam'), x.get('mode'), x.get('val'), x.get('start_value')))
        print('     range=%s range_abs=%s drag_direct=%s  ssKeys=%s'
              % (x.get('range'), x.get('range_abs'), x.get('drag_direct'),
                 x.get('state_sets')))

    print('\n[② 设 core=5 → %s' % d.get('coreSet5'))
    print('    调 __l2ListenerApply(1,...) → applyRet=%s' % d.get('applyRet'))
    print('    core 变化: %s → %s'
          % (d.get('coreBeforeApply'), d.get('coreAfterApply')))

    print('\n[③ **put 被调用记录**（这是决定性的）]')
    calls = d.get('calls') or []
    if not calls:
        print('    （无调用 ⇒ put 没被触发）')
    for c_ in calls:
        print('    pid=%-18s v=%-10s prio=%-5s blend=%s'
              % (c_.get('pid'), c_.get('v'), c_.get('prio'), c_.get('blend')))

    print('')
    print('=' * 96)
    print('⇒ 判据')
    print('  · 若 put 记录里 pid != touch_drag20 ⇒ **S813 的 tgt 解析取错参数**')
    print('  · 若 pid 对但 v=0 ⇒ cur 读成 -2 或 val 读成 0')
    print('  · 若 put 未被调用 ⇒ 通道在某个 continue 处提前跳过了')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())