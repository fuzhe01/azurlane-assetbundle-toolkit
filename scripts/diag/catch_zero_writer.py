#!/usr/bin/env python3
"""S827 抓 `commit` 时该参数的实际写入：谁把它写成 0。

## 已确认（S826）
```
手动 core=5 → 读 5
调 __l2ListenerApply(1,...) → applyRet=True, cntDelta=1
**立刻读** → **5**（值没变 ⇒ put 只是登记进 cells，未写 core）
pe.commit(c) → **0**（★ commit 导致 5 → 0，而不是 5+2=7）
```
⇒ 说明 commit 里该参数被写成 **0**，而不是我们 put 的 7

## 三个候选
```
(a) `_delayGate(pid)` 命中 ⇒ continue（跳过该 cell）⇒ 但那样会保留 5，不会变 0
(b) cells 里根本没有该参数（put 没进去）⇒ commit 遍历不到 ⇒ 但也不会写 0
(c) **model.loadParameters()** 把 core 恢复成"帧初快照"，而快照里该参数是 0
    ⇒ 而 commit 是在 loadParameters 之前还是之后？
    ⇒ 若 commit 在 loadParameters 之前 ⇒ 写入被 loadParameters 抹掉
(d) 产品每帧的 stateApply 里 put(该参数, 0) 优先级更高
```

## 本脚本（拦截写入，直接看是谁写的）
```
① 包装 core.setParameterValueById/ByIndex，记录每次写入 (pid, value, 调用栈首帧)
② 手动 core=5 → 调 change → commit
③ 打印所有对该参数的写入序列 + 来源
⇒ 能直接看到"谁写了 0"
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

    port = 14360
    prof = os.path.join(ROOT, '.diag', 's827_%d' % os.getpid())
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
    print('S827 拦截写入：谁把 %s 写成 0' % PARAM)
    print('=' * 96)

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
        const out={writes:[], seq:[]};

        /* ── 包装写入方法，只记录 PID 的写入 ── */
        const _sid=c.setParameterValueById.bind(c);
        const _six=c.setParameterValueByIndex.bind(c);
        const _add=c.addParameterValueById?c.addParameterValueById.bind(c):null;

        const tag=function(){
          const st=new Error().stack||'';
          const ls=st.split('\\n').slice(2,5).map(s=>s.trim().slice(0,70));
          return ls;
        };
        c.setParameterValueById=function(pid,v){
          if(String(pid)===PID){ out.writes.push({op:'byId', v:+Number(v).toFixed(4), st:tag()}); }
          return _sid(pid,v);
        };
        c.setParameterValueByIndex=function(i,v){
          if(i===ix){ out.writes.push({op:'byIdx', v:+Number(v).toFixed(4), st:tag()}); }
          return _six(i,v);
        };

        /* 停 ticker（尽力） */
        let tk=null;
        try{ const m=window.__l2ModelRef(); tk=m&&m.parent&&m.parent.parent&&m.parent.parent.ticker; }catch(e){}
        if(tk) try{ tk.stop(); }catch(e){}
        await t(400);

        /* 手动 core=5 */
        _six(ix, 5); c.update();
        await t(150);
        out.set5=rd();
        out.writes.length=0;   /* 清掉刚才的记录 */

        /* 读 cells 里是否已有该参数 */
        out.cellsHas=null;
        try{ out.cellsHas = pe.cells && pe.cells.has ? pe.cells.has(PID) : null; }catch(e){}

        /* 调 change */
        const c0=Number(window.__l2ListenerApplied||0);
        const rr=window.__l2ListenerApply(1,{actionName:'touch_idle1',idle:null,draw:'',param:null});
        out.applyRet=rr;
        out.cntDelta=Number(window.__l2ListenerApplied||0)-c0;
        out.cellsAfterApply=null;
        try{
          const cell=pe.cells && pe.cells.get ? pe.cells.get(PID) : null;
          out.cellsAfterApply = cell? {val:cell.val, prio:cell.prio, blend:cell.blend} : null;
        }catch(e){}
        out.immediate=rd();

        /* commit */
        try{ pe.commit(c); }catch(e){ out.commitErr=String(e&&e.message||e); }
        out.afterCommit=rd();
        out.cellsAfterCommit=null;
        try{ out.cellsAfterCommit = pe.cells && pe.cells.has ? pe.cells.has(PID) : null; }catch(e){}

        /* 手动 update 一帧（模拟 model.update + loadParameters） */
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        try{
          if(im && im.coreModel){
            out.beforeModelUpdate = rd();
            try{ im.coreModel.saveParameters&&im.coreModel.saveParameters(); }catch(e){}
            try{ im.coreModel.update&&im.coreModel.update(); }catch(e){}
            try{ im.coreModel.loadParameters&&im.coreModel.loadParameters(); }catch(e){}
            out.afterModelCycle = rd();
          }
        }catch(e){ out.mcErr=String(e&&e.message||e); }

        if(tk) try{ tk.start(); }catch(e){}

        /* 还原包装 */
        c.setParameterValueById=_sid; c.setParameterValueByIndex=_six;

        out.writes=out.writes.slice(0,30);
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

    print('\n  手动 core=5 → %s' % d.get('set5'))
    print('  cells.has(PID) 调用前 = %s' % d.get('cellsHas'))
    print('  调 change: applyRet=%s cntDelta=%s' % (d.get('applyRet'), d.get('cntDelta')))
    print('  cells 内容（apply 后）= %s' % json.dumps(d.get('cellsAfterApply'), ensure_ascii=False))
    print('  **立刻读** = %s' % d.get('immediate'))
    print('  commit 后 = %s   cells.has=%s' % (d.get('afterCommit'), d.get('cellsAfterCommit')))
    print('  手动 model 周期: before=%s → after=%s'
          % (d.get('beforeModelUpdate'), d.get('afterModelCycle')))

    print('\n  **所有对 %s 的写入（op, value, 栈）**:' % PARAM)
    ws_ = d.get('writes') or []
    if not ws_:
        print('    （无记录 ⇒ 我们包装的写入方法没被调用）')
    for w in ws_:
        print('    %-6s v=%-10s %s' % (w.get('op'), w.get('v'),
                                       (w.get('st') or [''])[0][:70]))

    print('')
    print('=' * 96)
    print('⇒ 判据')
    print('  · 若 writes 里有 v=0 且栈指向 commit ⇒ commit 写了 0')
    print('  · 若 writes 里只有 v=7 ⇒ 写入正确，0 来自 loadParameters（快照）')
    print('  · 若 writes 为空 ⇒ 写入路径不是这两个方法（可能是 add 或直接内存）')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())