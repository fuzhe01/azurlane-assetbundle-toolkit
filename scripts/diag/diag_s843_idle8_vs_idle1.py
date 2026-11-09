#!/usr/bin/env python3
"""S843 判定第 6 条：`anninvwang_2 / touch_idle8 / touch_drag8` 为何 put 只 2 次。

## 已确认的对照事实
```
同模型同参数，四个触发组的曲线**都**驱动 touch_drag8：
  touch_idle1 442参数 含 ✅   ⇒ put **188** 次  PASS  (end=3)
  touch_idle3 432参数 含 ✅   ⇒ （同族）
  touch_idle8 462参数 含 ✅   ⇒ put **2** 次    FAIL  (end=1)
  touch_idle9 464参数 含 ✅   ⇒ （同族）
⇒ 曲线不是差异源。差异只可能在 `touch_idle8` 这一条自身的判定路径。
```

## 唯一结构差异
```
state_sets = {touch_idle1:3, touch_idle3:3, touch_idle8:-3, touch_idle9:3}
              全部 mode=1（相对）
⇒ 当**当前动作 === touch_idle8** 时：
     `_own = _truthStateFor('touch_idle8')` 命中 keys，但 mode=1 ⇒ **continue**
     ⇒ `_own` 是 **空对象 `{}`**（不是 null！）
⇒ 而 stateApply 的放行门写的是 `if(inAction && !(k in _own) && !_anyTruth.has(k)) continue`
   `_own` 为空 ⇒ `!(k in _own)` 恒真 ⇒ 依赖 `_anyTruth` 放行
⇒ 若 `_anyTruth` 因**取表时机**（moc3 未加载）漏了 touch_drag8 ⇒ 被拦 ⇒ 只写事件那 2 次
```

## 判据（三个可判死的读数）
```
① 触发后读 `__l2Moc3ParamsReady` / `__MOC3_PARAMS` 是否为 null（懒加载时序）
② 直接读该动作下 `_anyTruth` 是否包含 'touch_drag8'（通过 __l2ListenerApply 的副作用间接看）
③ 对比 `touch_idle1`（put 188）与 `touch_idle8`（put 2）的 `_own`：前者应也空
   ⇒ 若两者 `_own` 都空但 put 差 188 vs 2，则差异不在 `_own`
```

用法：py -3 scripts/diag/diag_s843_idle8_vs_idle1.py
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
MODEL = 'anninvwang_2'
PID = 'touch_drag8'

# 对每个触发组：回 idle → play(trig) → 采 put 次数与末值
JS_RUN = r"""(()=>{return new Promise(function(res){
  const t=ms=>new Promise(r=>setTimeout(r,ms));
  (async()=>{
  try{
    const c=window.__l2CoreRef&&window.__l2CoreRef();
    const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
    if(!c||!pe) return res(JSON.stringify({err:'NO_REF'}));
    const PID='PIDV';
    const out={groups:[], moc3:null, truth:{}};

    try{
      const mp=window.__MOC3_PARAMS;
      out.moc3 = mp? (mp['MODELV']? {has:mp['MODELV'].size, pid:mp['MODELV'].has(PID)} : 'no_model') : 'null';
    }catch(e){ out.moc3=String(e); }

    for(const tr of ['touch_idle1','touch_idle8','touch_idle3','touch_idle9']){
      try{ out.truth[tr]=window.__l2TruthFor? window.__l2TruthFor(tr) : null; }catch(e){}
    }

    const calls=[];
    const _put=pe.put.bind(pe);
    pe.put=function(pid,v,prio,blend,delayMs){
      try{ if(String(pid)===PID && calls.length<5000) calls.push(+(+v).toFixed(4)); }catch(e){}
      return _put(pid,v,prio,blend,delayMs);
    };

    window.__l2play('idle'); await t(1200);

    for(const tr of ['touch_idle1','touch_idle8','touch_idle3','touch_idle9']){
      calls.length=0;
      const n0=calls.length;
      window.__l2play(tr);
      await t(2600);
      const i=c.getParameterIndex(PID);
      const core=i>=0?+c.getParameterValueByIndex(i).toFixed(3):null;
      const grp={};
      for(const v of calls) grp[v]=(grp[v]||0)+1;
      out.groups.push({trig:tr, put_n:calls.length, grp:grp, core:core,
                       actionList:(function(){try{
                         const m=window.__l2ModelRef&&window.__l2ModelRef();
                         const mm=m&&m.internalModel&&m.internalModel.motionManager;
                         return null;}catch(e){return null}})()});
      window.__l2play('idle'); await t(1200);
    }
    pe.put=_put;
    res(JSON.stringify(out));
  }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
  })();
});})()"""


def main():
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url = BASE + '?ship=' + MODEL
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='s843')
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
        time.sleep(2.5)

        js = JS_RUN.replace('PIDV', PID).replace('MODELV', MODEL)
        raw = pg.ev(js)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            print('raw:', str(raw)[:500]); return 3
        if d.get('err'):
            print('ERR:', d['err']); return 3

        print('\n' + '=' * 90)
        print('moc3 表: %s' % json.dumps(d.get('moc3'), ensure_ascii=False))
        print('_truthStateFor 结果:')
        for k, v in (d.get('truth') or {}).items():
            print('  %-14s -> %s' % (k, json.dumps(v, ensure_ascii=False)))
        print('\n各触发组实测:')
        print('  %-14s %8s %10s  %s' % ('trigger', 'put_n', 'core末值', 'put 值分组'))
        for g in (d.get('groups') or []):
            print('  %-14s %8d %10s  %s'
                  % (g.get('trig'), g.get('put_n'), g.get('core'),
                     json.dumps(g.get('grp'), ensure_ascii=False)))
        print('\n' + '=' * 90)
        print('判定')
        print('  · 若四个组 put_n 差异巨大且 _truth 都返回非空 ⇒ 差异在放行门而非数据')
        print('  · 若 moc3 为 null ⇒ 懒加载时序，_anyTruth 取不到表')
        print('=' * 90)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
