#!/usr/bin/env python3
"""S812 直接在页面里调试 `_listenerApplyFor` 为什么 n=0。

## S811 实测
```
播 touch_idle8 后：__l2ListenerApplied = **0**（且该变量本身是 undefined）
而 touch_drag8 从 0 → 2.6373（**曲线在驱动**）
⇒ 说明 change 通道**没写**（曲线单独把值带上去了）
```

## 真源数据（row 960012124）
```
parameter      touch_drag8
listener_data  {"change": [[1,["touch_idle1"],3],[1,["touch_idle3"],3],
                           [1,["touch_idle8"],-3],[1,["touch_idle9"],3]], "type": 1}
⇒ type=1、change 里含 "touch_idle8" ⇒ 应命中
```

## 本脚本逐层检查 `_listenerApplyFor(1, ctx)` 内部
```
① 手动调 __l2ListenerApply(1,{actionName:'touch_idle8'}) 看返回值
② 若返回 false ⇒ 逐步检查：
   · rows 是否取到（KEY2ROWS_CACHE[sk.key] 长度）
   · matchName 算出什么
   · 是否有 type=1 且 change 含该名的行
   · execL.put 是否可调用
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
MODEL = 'anninvwang_2'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14160
    prof = os.path.join(ROOT, '.diag', 's812_%d' % os.getpid())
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
    time.sleep(7.0)

    print('')
    print('=' * 94)
    print('S812 调试 _listenerApplyFor 为什么 n=0')
    print('=' * 94)

    print('\n[① 手动调 __l2ListenerApply(1, {actionName:"touch_idle8"})]')
    print('  ' + str(ev("""(()=>{try{
      const before=Number(window.__l2ListenerApplied||0);
      const r=window.__l2ListenerApply(1, {actionName:'touch_idle8', idle:0, draw:'', param:null});
      const after=Number(window.__l2ListenerApplied||0);
      return JSON.stringify({ret:r, before:before, after:after,
        appliedIsUndef:(window.__l2ListenerApplied===undefined)});
    }catch(e){return 'EXC:'+e.message;}})()""", 25))[:400])

    print('\n[② 内部状态：rows / cache / sk.key]')
    print('  ' + str(ev("""(()=>{try{
      const out={};
      /* KEY2ROWS_CACHE 是否是模块内变量？能否从 window 读到？ */
      out.hasCacheOnWindow = (typeof window.KEY2ROWS_CACHE!=='undefined');
      out.rowsFn = typeof window.__l2Rows;
      if(typeof window.__l2Rows==='function'){
        const rs=window.__l2Rows();
        out.rowsN = rs?rs.length:0;
        /* 该模型里 type=1 且有 change 的行 */
        const t1=(rs||[]).filter(r=>r&&r.listener_data&&Number(r.listener_data.type)===1&&r.listener_data.change);
        out.type1N=t1.length;
        /* 其中 change 含 touch_idle8 的 */
        const hit=t1.filter(r=>{
          const ch=r.listener_data.change||[];
          for(const e of ch){
            if(!Array.isArray(e)||e.length<3) continue;
            const nm=(e[1]||[]).map(x=>String(x).toLowerCase().replace(/_/g,''));
            if(nm.indexOf('touchidle8')>=0) return true;
          }
          return false;
        });
        out.hitN=hit.length;
        out.hitSample=hit.slice(0,3).map(r=>({param:r.param,
          change:JSON.stringify(r.listener_data.change).slice(0,120)}));
      }
      return JSON.stringify(out);
    }catch(e){return 'EXC:'+e.message;}})()""", 30))[:900])

    print('\n[③ paramExec.put 可调用性]')
    print('  ' + str(ev("""(()=>{try{
      const pe=window.__l2ParamExecRef();
      return JSON.stringify({type:typeof pe, putType:typeof (pe&&pe.put),
        keys:pe?Object.keys(pe):null});
    }catch(e){return 'EXC:'+e.message;}})()""", 25))[:300])

    print('\n[④ 直接模拟内部循环（不经 _listenerApplyFor 的黑盒）]')
    print('  ' + str(ev("""(()=>{try{
      const rs=(window.__l2Rows?window.__l2Rows():[])||[];
      const norm=(s)=>String(s).toLowerCase().replace(/_/g,'');
      const cands=['touchidle8', norm('touch_idle8')];
      let hits=[], writes=[];
      const pe=window.__l2ParamExecRef();
      for(const r of rs){
        if(!r||!r.listener_data) continue;
        const ld=r.listener_data;
        if(Number(ld.type)!==1) continue;
        if(!ld.change||!ld.change.length) continue;
        for(const ent of ld.change){
          if(!Array.isArray(ent)||ent.length<3) continue;
          const mode=ent[0], names=ent[1], val=ent[2];
          if(!Array.isArray(names)) continue;
          const nm=names.map(x=>norm(x));
          const hit=cands.find(c=>nm.indexOf(c)>=0);
          if(!hit) continue;
          hits.push({param:r.param, val:val, mode:mode, hit:hit});
          if(r.param && pe && typeof pe.put==='function'){
            pe.put(String(r.param), (mode===1? val+0 : val), 30);
            writes.push({param:r.param, v:val});
          }
        }
      }
      return JSON.stringify({hitsN:hits.length, hits:hits.slice(0,5),
                             writesN:writes.length});
    }catch(e){return 'EXC:'+e.message;}})()""", 30))[:700])

    print('')
    print('=' * 94)
    print('⇒ 判据')
    print('  · 若 ② 的 hitN=0 ⇒ 数据层就不匹配（rows 里没有 type=1 含 touch_idle8 的行）')
    print('  · 若 hitN>0 但 ① 返回 false ⇒ _listenerApplyFor 内部有别的短路')
    print('  · 若 ④ writesN>0 ⇒ pe.put 可用 ⇒ 问题一定在 _listenerApplyFor 的逻辑里')
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())