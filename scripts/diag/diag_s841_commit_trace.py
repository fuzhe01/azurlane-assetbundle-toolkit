#!/usr/bin/env python3
"""S841 决定性：手动 `__l2ListenerApply` 后，core 到底有没有被写。

## 已确证（S840）
```
__l2ListenerApply(1,{actionName:'touch_idle1'}) ⇒ ret:true, 计数器 6→7
⇒ 函数进去了、put 也调了（调用点无异常）
但 S838 里 before=0 / after=0 ⇒ **core 读回仍是 0**
```

## 待判死的两个候选
```
H1 `put` 只是登记（进 cells），真正写 core 在下一帧 `commit`
   而 `commit` 里有 `_delayGate` / "值达目标就不写" 门 ⇒ 这一次被吞
   ⇒ 判据：等 1~3 帧（100~300ms）后再读 core，若变成期望值则 H1 成立
   ⇒ 这不算缺陷：真源也是"设目标 → 逐帧收敛"，只是需要时间

H2 `stateApply` 后续覆盖
   本帧 commit 写了，但同一帧的其它层（motion 曲线 / actionStatePins）又改回去
   ⇒ 判据：拦截 commit 之后立刻读（`__l2CommitLast`），若中过期望值而最终不是 ⇒ H2
```

## 关键区分手段
用 `__l2CommitWatch` 记录**每次 commit 写进 core 的实际值**（产品自带出口），
它的时间序列能直接区分「没写」和「写了又被盖」。

用法：py -3 scripts/diag/diag_s841_commit_trace.py
"""
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, '..'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
CASE = ('anninvwang_2', 'touch_idle1', 'touch_drag8', 3.0)

# 一次性装好：watch + 逐帧采样 + 手动触发，全部在一个 Promise 里完成
JS = r"""(()=>{return new Promise(function(res){
  const t=ms=>new Promise(r=>setTimeout(r,ms));
  (async()=>{
  try{
    const c=window.__l2CoreRef&&window.__l2CoreRef();
    const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
    if(!c||!pe) return res(JSON.stringify({err:'NO_REF'}));
    const PID='%s', TRIG='%s', EXPECT=%s;
    const out={expect:EXPECT};

    /* ① 装 put 拦截（同步安装，在调用之前） */
    const calls=[];
    const _put=pe.put.bind(pe);
    pe.put=function(pid,v,prio,blend,delayMs){
      try{ if(String(pid)===PID && calls.length<500)
        calls.push({t:+(performance.now()).toFixed(0), v:+(+v).toFixed(4), prio:prio}); }catch(e){}
      return _put(pid,v,prio,blend,delayMs);
    };
    /* ② 打开产品自带 commit 采样 */
    try{ window.__l2CommitWatch = window.__l2CommitWatch||new Set(); window.__l2CommitWatch.add(PID); }catch(e){}

    await t(300);
    out.core_before = (function(){ const i=c.getParameterIndex(PID); return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null; })();

    /* ③ 手动触发（同步调用） */
    const t0=performance.now();
    out.ret = window.__l2ListenerApply(1,{actionName:TRIG,idle:null,draw:'',param:null});
    out.core_immediately_after = (function(){ const i=c.getParameterIndex(PID); return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null; })();

    /* ④ 逐帧观察 900ms */
    const trace=[];
    for(let k=0;k<30;k++){
      await t(30);
      const i=c.getParameterIndex(PID);
      const v=i>=0?+c.getParameterValueByIndex(i).toFixed(4):null;
      trace.push({dt:+(performance.now()-t0).toFixed(0), v:v,
                  commit:(window.__l2CommitLast&&window.__l2CommitLast[PID]!==undefined)?+window.__l2CommitLast[PID]:null});
    }
    pe.put=_put;
    out.calls=calls.slice(0,12);
    out.trace=trace;
    out.final = trace.length? trace[trace.length-1].v : null;
    out.commit_last = (window.__l2CommitLast&&window.__l2CommitLast[PID]!==undefined)?+window.__l2CommitLast[PID]:null;
    out.commit_at = window.__l2CommitLastAt||null;
    res(JSON.stringify(out));
  }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
  })();
});})()"""


def main():
    import cdp_helper
    import cdp_wait
    model, trig, pid, expect = CASE
    os.environ.setdefault('AL_GPU', '1')
    url = BASE + '?ship=' + model
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='s841')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
        print('ready', ok, secs)
        if not ok:
            return 2
        for _ in range(160):
            time.sleep(0.7)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                     "catch(e){return false}})()") is True:
                break
        pg.detach_frames(fps=60)
        print('fps', round(pg.require_frames(seconds=1.5), 1))
        time.sleep(2.0)
        pg.ev("(()=>{try{return window.__l2play?window.__l2play('idle'):0}catch(e){return 0}})()")
        time.sleep(1.5)

        raw = pg.ev(JS % (pid, trig, expect))
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            print('raw:', str(raw)[:500]); return 3
        if d.get('err'):
            print('ERR:', d['err']); return 3

        print('\n' + '=' * 90)
        print('手动 __l2ListenerApply(1, {%r})' % trig)
        print('=' * 90)
        print('  ret                    = %s' % d.get('ret'))
        print('  core 调用前            = %s' % d.get('core_before'))
        print('  core 调用后（立即）    = %s' % d.get('core_immediately_after'))
        print('  core 最终（900ms后）   = %s' % d.get('final'))
        print('  commit 最后写入值      = %s' % d.get('commit_last'))

        print('\n  put 拦截记录（前 12 条，含 t）:')
        for c_ in (d.get('calls') or []):
            print('    t=%s v=%s prio=%s' % (c_.get('t'), c_.get('v'), c_.get('prio')))

        print('\n  逐帧轨迹（dt, core值, commit值）:')
        tr = d.get('trace') or []
        for p in tr[:20]:
            print('    +%-5sms  core=%-10s commit=%-10s' % (p.get('dt'), p.get('v'), p.get('commit')))
        vals = [p['v'] for p in tr if p.get('v') is not None]
        if vals:
            print('\n  轨迹首=%s 最大=%s 末=%s' % (vals[0], max(vals), vals[-1]))

        print('\n' + '=' * 90)
        print('判定')
        print('  put 有记录但 commit 恒空  ⇒ put 进的是 cells，但本帧被门挡掉没 commit')
        print('  commit 有值但 core 读回 0 ⇒ 写入后又被覆盖（loadParameters / 曲线）')
        print('  core 最终 == %s         ⇒ 只是需要时间（H1，非缺陷）' % expect)
        print('=' * 90)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
