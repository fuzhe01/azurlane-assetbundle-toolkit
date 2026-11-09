#!/usr/bin/env python3
"""S831 判定第二个写者：`put v=-1` 每帧覆盖 `_listenerApplyFor` 写的 v=1。

## 已确认事实（S830 拦截 put）
```
yuanchou_3 / ZD1 / trigger=touch_idle30 / change=[[1,["touch_idle30"],-1]]
  put t=403 v= 1   ← 正确（_listenerApplyFor：cur=0 + (-1) ⇒ abs ⇒ 1）
  put t=408 v=-1   ← ★ 第二写者，每帧重复
  put t=428 v=-1
  ...（共 213 次）   轨迹全程 0（被钳到 range[0,1] 下界）
```
⇒ `v=-1` **恰好等于 `state_sets['touch_idle30']` 的原始值**（未过 `_relFix`、未做相对解析）

## 两个候选写者
```
W1 `stateApply` 的 actionStatePins 重申（L9743 段）
     `_truthStateFor(g)` 产出 out['ZD1'] = state_sets['touch_idle30'] = **-1**
     然后每帧 paramExec.put(k, v, P_STATE=30) ⇒ 每帧 -1  ✅ 形状完全一致
W2 `_smoothTw`（P_SMOOTH=20）
     优先级只有 20 < P_STATE 30 ⇒ 压不过，且 put 序列里应出现中间插值 ⇒ 不符
```

## 判据（可判死）
```
① `__l2TruthFor('touch_idle30')` 是否返回 {'ZD1': -1}   ⇒ 直接证据
② pins 里 `ZD1` 是否为 -1                              ⇒ 直接证据
③ 关掉 actionStatePins（清空）后轨迹是否变成 1         ⇒ 因果证明（最强）
④ `_truthStateFor` 对 mode=1 条目是否**没做**相对解析    ⇒ 代码级根因
```

用法：py -3 scripts/diag/probe_second_writer.py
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
MODEL = 'yuanchou_3'
TRIG = 'touch_idle30'
PID = 'ZD1'
EXPECT = 1.0

JS_ARM = r"""(()=>{
  try{
    const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
    if(!pe) return 'NO_REF';
    const st={calls:[], trace:[], t0:performance.now()};
    const _put=pe.put.bind(pe);
    pe.put=function(pid,v,prio,blend,delayMs){
      try{ if(st.calls.length<3000)
        st.calls.push({t:+(performance.now()-st.t0).toFixed(0), pid:String(pid),
                       v:isFinite(+v)?+ (+v).toFixed(4):String(v), prio:prio}); }catch(e){}
      return _put(pid,v,prio,blend,delayMs);
    };
    st.restore=()=>{ try{ pe.put=_put; }catch(e){} };
    window.__s831=st;
    return 'OK';
  }catch(e){ return 'EXC '+e; }
})()"""

JS_TRUTH = r"""(()=>{try{
  const t=window.__l2TruthFor?window.__l2TruthFor('%s'):null;
  const pins=(window.__actionStatePinsByModel||{})['%s']||null;
  return JSON.stringify({truth:t, pins:pins});
}catch(e){return 'EXC '+e}})()"""

JS_START = r"""(()=>{try{
  const st=window.__s831; if(!st) return 'NO_STATE';
  st.trace=[]; st.calls.length=0; st.t0=performance.now();
  st.timer=setInterval(()=>{
    try{
      const c=window.__l2CoreRef&&window.__l2CoreRef(); if(!c) return;
      const v=+c.getParameterValueById('%s');
      if(st.trace.length<1500) st.trace.push(+v.toFixed(4));
    }catch(e){}
  }, 100);
  return 'STARTED';
}catch(e){return 'EXC '+e}})()"""

JS_STOP = r"""(()=>{try{
  const st=window.__s831; if(!st) return 'NO_STATE';
  if(st.timer){clearInterval(st.timer); st.timer=null;}
  const pins=(window.__actionStatePinsByModel||{})['%s']||null;
  return JSON.stringify({calls:st.calls, trace:st.trace, pins_now:pins});
}catch(e){return 'EXC '+e}})()"""

JS_CLEARPINS = r"""(()=>{try{
  const m=window.__actionStatePinsByModel||{};
  const p=m['%s']; if(p){ for(const k in p) delete p[k]; }
  return JSON.stringify(m['%s']||{});
}catch(e){return 'EXC '+e}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def run_once(pg, label, clear_pins):
    pg.ev(JS_PLAY % 'idle')
    time.sleep(1.5)
    if clear_pins:
        r = pg.ev(JS_CLEARPINS % (MODEL, MODEL))
        print('   [清空 pins] 结果=%s' % r)
    tr0 = pg.ev(JS_TRUTH % (TRIG, MODEL))
    print('   [触发前] truth=%s' % tr0)
    pg.ev(JS_ARM)
    pg.ev(JS_START % PID)
    time.sleep(0.4)
    pr = pg.ev(JS_PLAY % TRIG)
    time.sleep(4.5)
    raw = pg.ev(JS_STOP % MODEL)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        d = {}
    calls = [c for c in (d.get('calls') or []) if c.get('pid') == PID]
    tr = [v for v in (d.get('trace') or []) if isinstance(v, (int, float))]
    byv = {}
    for c in calls:
        byv[c['v']] = byv.get(c['v'], 0) + 1
    print('   play=%s  put 共 %d 次（ZD1）  按值分组: %s'
          % (pr, len(calls), json.dumps(byv, ensure_ascii=False)))
    print('   轨迹 %d 点  首=%s 末=%s  最大=%s'
          % (len(tr), tr[0] if tr else None, tr[-1] if tr else None,
             max(tr) if tr else None))
    print('   [触发后] pins=%s' % json.dumps(d.get('pins_now'), ensure_ascii=False))
    return {'label': label, 'calls': len(calls), 'by_value': byv,
            'end': (tr[-1] if tr else None), 'max': (max(tr) if tr else None),
            'pins': d.get('pins_now')}


def main():
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + MODEL
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s831')
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.0fs %r' % (secs, last))
            return 2
        for _ in range(160):
            time.sleep(0.7)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                     "catch(e){return false}})()") is True:
                break
        pg.detach_frames(fps=60)
        print('帧源 %.1f fps' % pg.require_frames(seconds=1.5))

        print('\n[对照 A] 正常路径（pins 不清空）')
        a = run_once(pg, 'normal', False)
        print('\n[对照 B] 清空 actionStatePins 后（因果证明）')
        b = run_once(pg, 'nopins', True)

        print('\n' + '=' * 96)
        print('判定')
        print('  A.by_value 里有 -1 且 B 里没有  ⇒ `_truthStateFor`/pins 是第二写者 ✅')
        print('  B.end ≈ %.2f（期望值）           ⇒ 清 pins 后行为正确 ⇒ 根因在 pins 侧' % EXPECT)
        print('=' * 96)
        print('A: %s' % json.dumps(a, ensure_ascii=False))
        print('B: %s' % json.dumps(b, ensure_ascii=False))

        out = os.path.join(_HERE, '..', '..', '.diag', 's831_second_writer.json')
        json.dump({'A': a, 'B': b}, open(out, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('\n落盘: %s' % os.path.normpath(out))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
