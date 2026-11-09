#!/usr/bin/env python3
"""S830 判定：`listener_data.change` 的写入是**一次性**还是**每帧持续**（真源是后者）。

## 为什么要做这个判定（S829 之后仍 FAIL 的两类）
```
A 类「漏写」（6 条）：expect +10 / +50 / +100 / +1，观测 **恰好 0.0000**
   例 yuanchou_3 / ZD1   change=[[1,["touch_drag3","touch_drag4"],0.5],[1,["touch_idle30"],-1]]
       trigger=touch_idle30  delta=-1  baseline=0  ⇒ 期望 abs(0-1)=1
B 类「值不对」（含 065）：expect 12 / 0，观测 11.6666 / 10.7997 / 6.2999 / 7.1996
   例 ougen_8 / ButtHeart1  change=[[2,["touch_idle11"],12],[2,["touch_idle24"],0]]
       trigger=touch_idle11  绝对写 12   smooth=3000
```

## 两个互斥假设（本脚本用来判死其中一个）
```
H1「评估器窗口太短」：写入正确且**持续**，只是采样点落在过渡中
     ⇒ 轨迹应单调逼近期望值，最终**停在**期望值
H2「产品写入是一次性」：真源每帧写 parameterTargetValue（live2ddrag.lua:820-830），
     本页只 put 一次（cells 每帧 commit 后 clear）⇒ 下一帧运动曲线把它覆盖
     ⇒ 轨迹应在写入瞬间**跳一下**然后被拉走，最终不等于期望值
```

## 判据（可判死，不靠感觉）
```
① put 被调用次数：1 次 ⇒ 一次性；>1 次且每帧都有 ⇒ 持续
② 轨迹末值 == 期望值（容差 0.02）⇒ H1；否则 H2
③ 轨迹是否出现「先到期望值、再被拉走」 ⇒ H2 的强证据
④ `__l2SmoothCfg.on`：若为 false ⇒ **产品平滑层没开** ⇒ 任何"平滑没跑完"的解释都不成立
```

用法：py -3 scripts/diag/probe_listener_persist.py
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

# (model, trigger_group, param, expect_value, note)
CASES = [
    ('ougen_8', 'touch_idle11', 'ButtHeart1', 12.0, 'B 类 absolute 12 / smooth=3000'),
    ('ougen_8', 'touch_idle24', 'ButtHeart1', 0.0, 'B 类 absolute 0 / 紧接上一条'),
    ('yuanchou_3', 'touch_idle30', 'ZD1', 1.0, 'A 类 relative -1 ⇒ abs ⇒ 1'),
    ('nabulesi_2', 'touch_idle4', 'touch_drag10', 50.0, 'A 类 relative -50 ⇒ abs ⇒ 50'),
]

# 在页内一次性装好「put 拦截 + 轨迹采样」，避免跨页面往返造成的采样空洞。
JS_ARM = r"""(()=>{
  try{
    if(window.__s830 && window.__s830.armed) return 'ALREADY';
    const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
    const core=window.__l2CoreRef&&window.__l2CoreRef();
    if(!pe||!core) return 'NO_REF';
    const st={armed:true, calls:[], trace:[], cfg:null, shadow:null, t0:performance.now()};
    const _put=pe.put.bind(pe);
    pe.put=function(pid,v,prio,blend,delayMs){
      try{ if(st.calls.length<4000)
        st.calls.push({t:+(performance.now()-st.t0).toFixed(0), pid:String(pid),
                       v:isFinite(+v)?+ (+v).toFixed(4):String(v), prio:prio}); }catch(e){}
      return _put(pid,v,prio,blend,delayMs);
    };
    st.restore=()=>{ try{ pe.put=_put; }catch(e){} };
    window.__s830=st;
    st.grab=()=>{ try{
      st.cfg=window.__l2SmoothCfg?JSON.parse(JSON.stringify(window.__l2SmoothCfg)):null;
      st.shadow=window.__l2SmoothShadow?Object.keys(window.__l2SmoothShadow):null;
    }catch(e){} };
    return 'OK';
  }catch(e){ return 'EXC '+e; }
})()"""

JS_START = r"""(()=>{
  try{
    const st=window.__s830; if(!st) return 'NO_STATE';
    st.trace=[]; st.calls.length=0; st.t0=performance.now();
    st.timer=setInterval(()=>{
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const s=window.__l2StateData&&window.__l2StateData();
        if(!c) return;
        const v=+c.getParameterValueById('%s');
        if(st.trace.length<2000)
          st.trace.push({t:+(performance.now()-st.t0).toFixed(0),
                         v:isFinite(v)?+v.toFixed(4):null,
                         g:String((s&&s.actionName)||'')});
      }catch(e){}
    }, 100);
    return 'STARTED';
  }catch(e){ return 'EXC '+e; }
})()"""

JS_STOP = r"""(()=>{
  try{
    const st=window.__s830; if(!st) return 'NO_STATE';
    if(st.timer){ clearInterval(st.timer); st.timer=null; }
    return JSON.stringify({trace:st.trace, calls:st.calls, cfg:st.cfg, shadow:st.shadow});
  }catch(e){ return 'EXC '+e; }
})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def summarize(trace, expect):
    """把轨迹压成判定所需的三个事实，不打印全量（省上下文）。"""
    if not trace:
        return {'n': 0}
    vals = [p['v'] for p in trace if isinstance(p.get('v'), (int, float))]
    if not vals:
        return {'n': 0}
    hit = [i for i, v in enumerate(vals) if abs(v - expect) <= 0.02]
    peak = max(vals, key=lambda v: abs(v - expect))
    # 「先到期望、再被拉走」：命中后仍出现偏离 > 容差的点
    drift_back = None
    if hit:
        last_hit = hit[-1]
        after = vals[last_hit + 1:]
        off = [v for v in after if abs(v - expect) > 0.02]
        if off:
            drift_back = {'last_hit_at_ms': trace[last_hit]['t'],
                          'then_off_to': off[-1], 'end': vals[-1]}
    return {'n': len(vals), 'first': vals[0], 'peak': round(peak, 4),
            'end': round(vals[-1], 4),
            'hit_expect': bool(hit), 'hit_at_ms': (trace[hit[0]]['t'] if hit else None),
            'drift_back': drift_back}


def main():
    import chrome_tree as CT
    import cdp_helper
    import cdp_wait

    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s830')
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.0fs %r' % (secs, last))
            return 2
        # 等模型
        for _ in range(160):
            time.sleep(0.7)
            r = pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                      "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                      "catch(e){return false}})()")
            if r is True:
                break
        pg.detach_frames(fps=60)
        fps = pg.require_frames(seconds=1.5)
        print('帧源 %.1f fps' % fps)

        results = []
        for model, trig, pid, expect, note in CASES:
            tgt = BASE + '?ship=' + model
            pg.cmd('Page.navigate', {'url': tgt})
            t0 = time.time()
            while time.time() - t0 < 90:
                time.sleep(0.5)
                if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                         "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                    break
            for _ in range(160):
                time.sleep(0.7)
                if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                         "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                         "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                         "catch(e){return false}})()") is True:
                    break
            pg.detach_frames(fps=60)
            pg.require_frames(seconds=1.0)

            arm = pg.ev(JS_ARM)
            # 先回待机
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.2)
            pg.ev("(()=>{try{window.__s830&&window.__s830.grab&&window.__s830.grab();"
                  "return 1}catch(e){return 0}})()")
            st = pg.ev(JS_START % pid)
            time.sleep(0.4)
            pr = pg.ev(JS_PLAY % trig)
            time.sleep(9.0)          # 覆盖 3000ms 平滑 + 回落
            raw = pg.ev(JS_STOP)
            try:
                d = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                d = {}
            sm = summarize(d.get('trace') or [], expect)
            calls = [c for c in (d.get('calls') or []) if c.get('pid') == pid]
            results.append(dict(model=model, trig=trig, param=pid, expect=expect, note=note,
                                arm=arm, play_ret=pr, summary=sm,
                                put_n=len(calls), put_first=calls[:4], put_last=calls[-2:],
                                cfg=d.get('cfg'), shadow_keys=d.get('shadow')))
            print('\n── %s / %s  trigger=%s  expect=%s'
                  % (model, pid, trig, expect))
            print('   %s' % note)
            print('   arm=%s play=%s  put_n=%d' % (arm, pr, len(calls)))
            print('   平滑层 cfg=%s  shadow_keys=%s' % (d.get('cfg'), d.get('shadow')))
            print('   轨迹 %d 点  first=%s peak=%s end=%s  hit=%s@%sms'
                  % (sm.get('n'), sm.get('first'), sm.get('peak'), sm.get('end'),
                     sm.get('hit_expect'), sm.get('hit_at_ms')))
            if sm.get('drift_back'):
                print('   ★ 命中后被拉走: %s' % json.dumps(sm['drift_back'], ensure_ascii=False))
            if calls:
                print('   put 前: %s' % json.dumps(calls[:4], ensure_ascii=False))
                print('   put 后: %s' % json.dumps(calls[-2:], ensure_ascii=False))

        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           '..', '..', '.diag', 's830_listener_persist.json')
        json.dump(results, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('\n落盘: %s' % os.path.normpath(out))

        print('\n' + '=' * 96)
        print('判据：put_n==1 且 end!=expect 且 hit→drift_back ⇒ **产品一次性写入**（真源每帧写）')
        print('      put_n>1 且 end==expect        ⇒ **只是评估器窗口**')
        print('=' * 96)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
