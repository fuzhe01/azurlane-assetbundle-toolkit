#!/usr/bin/env python3
"""S833 验证 S832 三处修复：相对语义（mode=1）是否真的生效。

## 修的三处
```
① build_ship_l2d_map.py  导出 `state_modes`（触发器名 → 1相对/2绝对）
② _truthStateFor          mode=1 **不进 pins**（否则每帧重申原始增量 ⇒ 钉死下界）
③ _listenerApplyFor       mode=1 解算后的**绝对值写回 pins**（持久层）
```

## 判据（全部可判死）
```
A 相对类：yuanchou_3/ZD1 touch_idle30 期望 1（0 + (-1) ⇒ abs ⇒ 1）
          nabulesi_2/touch_drag10 touch_idle4 期望 50
          ankeleiqi_4/touch_drag9 touch_idle14 期望 10
  ⇒ 「命中期望值」且「不被拉回 0」
B 绝对类（回归）：ougen_8/ButtHeart1 touch_idle11 期望 12，touch_idle24 期望 0
  ⇒ S832 不能让 mode=2 的行为变差
C 阴性对照：同一参数**不触发**时应停在 0（证明不是"无脑写死"）
D 全库结构：state_modes 覆盖 59 行，键集与 state_sets **完全一致**
```

用法：py -3 scripts/diag/verify_s832_relative.py
"""
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
MAP = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

# (模型, 触发组, 参数, 期望值, 类别)
CASES = [
    ('yuanchou_3', 'touch_idle30', 'ZD1', 1.0, 'A 相对'),
    ('nabulesi_2', 'touch_idle4', 'touch_drag10', 50.0, 'A 相对'),
    ('ankeleiqi_4', 'touch_idle14', 'touch_drag9', 10.0, 'A 相对'),
    ('beilaosenlin_2', 'touch_idle18', 'dxbz4', 1.0, 'A 相对'),
    ('ougen_8', 'touch_idle11', 'ButtHeart1', 12.0, 'B 绝对回归'),
    ('ougen_8', 'touch_idle24', 'ButtHeart1', 0.0, 'B 绝对回归'),
]

JS_ARM = r"""(()=>{try{
  const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe) return 'NO_REF';
  const st={calls:[],trace:[],t0:performance.now()};
  const _put=pe.put.bind(pe);
  pe.put=function(pid,v,prio,blend,delayMs){
    try{ if(st.calls.length<3000)
      st.calls.push({t:+(performance.now()-st.t0).toFixed(0),pid:String(pid),
                     v:isFinite(+v)?+(+v).toFixed(4):String(v)}); }catch(e){}
    return _put(pid,v,prio,blend,delayMs);
  };
  st.restore=()=>{try{pe.put=_put;}catch(e){}};
  window.__s833=st;
  return 'OK';
}catch(e){return 'EXC '+e}})()"""

JS_START = r"""(()=>{try{
  const st=window.__s833; if(!st) return 'NO_STATE';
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
  const st=window.__s833; if(!st) return 'NO_STATE';
  if(st.timer){clearInterval(st.timer);st.timer=null;}
  const p=(window.__actionStatePinsByModel||{})['%s']||null;
  return JSON.stringify({calls:st.calls,trace:st.trace,pins:p});
}catch(e){return 'EXC '+e}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def wait_model(pg, budget=120):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.6)
        if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                 "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                 "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                 "catch(e){return false}})()") is True:
            return True
    return False


def main():
    # ── D 结构核对（不依赖浏览器）──
    print('=' * 90)
    print('D 全库结构：state_modes 键集必须与 state_sets 完全一致')
    print('=' * 90)
    d = json.load(open(MAP, encoding='utf-8'))
    n_rows = n_modes = 0
    bad = []
    mode_hist = {1: 0, 2: 0}
    for m, rows in d.items():
        for r in rows:
            ss = r.get('state_sets')
            if not ss:
                continue
            n_rows += 1
            sm = r.get('state_modes')
            if sm is None:
                bad.append((m, r.get('param'), 'MISSING state_modes'))
                continue
            n_modes += 1
            if set(sm) != set(ss):
                bad.append((m, r.get('param'), 'KEY MISMATCH', sorted(set(ss) - set(sm)),
                            sorted(set(sm) - set(ss))))
            for k, v in sm.items():
                mode_hist[v] = mode_hist.get(v, 0) + 1
    print('带 state_sets 的行 %d / 带 state_modes 的行 %d' % (n_rows, n_modes))
    print('条目 mode 分布: %s' % json.dumps(mode_hist))
    if bad:
        print('✗ 异常 %d 条: %s' % (len(bad), bad[:5]))
    else:
        print('✅ 全部键集一致')

    # ── A/B 行为验证 ──
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s833')
    results = []
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.0fs %r' % (secs, last))
            return 2
        wait_model(pg)
        pg.detach_frames(fps=60)
        fps = pg.require_frames(seconds=1.5)
        print('\n帧源 %.1f fps' % fps)
        print('=' * 90)
        print('A/B 行为验证')
        print('=' * 90)

        for model, trig, pid, expect, cat in CASES:
            tgt = BASE + '?ship=' + model
            pg.cmd('Page.navigate', {'url': tgt})
            t0 = time.time()
            while time.time() - t0 < 90:
                time.sleep(0.5)
                if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                         "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                    break
            if not wait_model(pg):
                print('\n✗ %s / %s 模型未就绪' % (model, pid))
                results.append(dict(model=model, param=pid, expect=expect,
                                    cat=cat, ok=False, why='MODEL_NOT_READY'))
                continue
            pg.detach_frames(fps=60)
            pg.require_frames(seconds=1.0)

            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.5)
            base = pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                         "return +c.getParameterValueById('%s');}catch(e){return null}})()" % pid)
            pg.ev(JS_ARM)
            pg.ev(JS_START % pid)
            time.sleep(0.4)
            pr = pg.ev(JS_PLAY % trig)
            time.sleep(6.0)
            raw = pg.ev(JS_STOP % model)
            try:
                dd = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                dd = {}
            tr = [v for v in (dd.get('trace') or []) if isinstance(v, (int, float))]
            calls = [c for c in (dd.get('calls') or []) if c.get('pid') == pid]
            n_hit = sum(1 for v in tr if abs(v - expect) <= 0.02)
            end = tr[-1] if tr else None
            ok_case = bool(tr) and abs((end if end is not None else 9e9) - expect) <= 0.02
            print('\n── [%s] %s / %s  trigger=%s  期望=%s'
                  % (cat, model, pid, trig, expect))
            print('   play=%s  基线=%s  轨迹 %d 点' % (pr, base, len(tr)))
            print('   轨迹前8: %s' % tr[:8])
            print('   末值=%s  命中次数=%d/%d  put(该参数)=%d'
                  % (end, n_hit, len(tr), len(calls)))
            if calls:
                grp = {}
                for c in calls:
                    grp[c['v']] = grp.get(c['v'], 0) + 1
                print('   put 值分组: %s' % json.dumps(grp, ensure_ascii=False))
            print('   %s' % ('✅ PASS' if ok_case else '❌ FAIL'))
            results.append(dict(model=model, trig=trig, param=pid, expect=expect, cat=cat,
                                baseline=base, end=end, hits=n_hit, n=len(tr),
                                put_n=len(calls), ok=ok_case, trace_head=tr[:8]))

        # ── C 阴性对照：不触发 ⇒ 应停在 0 ──
        print('\n' + '=' * 90)
        print('C 阴性对照：只回待机、不触发 ⇒ 该参数应停在基线（证明不是"无脑写死"）')
        print('=' * 90)
        tgt = BASE + '?ship=yuanchou_3'
        pg.cmd('Page.navigate', {'url': tgt})
        time.sleep(3.0)
        wait_model(pg)
        pg.detach_frames(fps=60)
        for _ in range(2):
            pg.ev(JS_PLAY % 'idle')
            time.sleep(2.0)
        v0 = pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                   "return +c.getParameterValueById('ZD1');}catch(e){return null}})()")
        print('   ZD1（不触发 touch_idle30）= %s' % v0)
        neg_ok = (v0 is not None and abs(float(v0)) <= 0.02)
        print('   %s' % ('✅ 阴性对照通过（未被写死）' if neg_ok else '❌ 被无条件写入'))

    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── 汇总 ──
    a = [r for r in results if r['cat'].startswith('A')]
    b = [r for r in results if r['cat'].startswith('B')]
    pa = sum(1 for r in a if r['ok'])
    pb = sum(1 for r in b if r['ok'])
    print('\n' + '=' * 90)
    print('汇总  A 相对 %d/%d  |  B 绝对回归 %d/%d  |  C 阴性 %s  |  D 结构 %s'
          % (pa, len(a), pb, len(b),
             '通过' if neg_ok else '失败',
             '通过' if not bad else '失败'))
    print('=' * 90)

    out = os.path.join(_ROOT, '.diag', 's833_relative.json')
    json.dump({'structure': {'rows': n_rows, 'modes': n_modes,
                             'mode_hist': mode_hist, 'bad': bad},
               'cases': results, 'negctl_zd1': v0, 'negctl_ok': neg_ok},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if (pa == len(a) and pb == len(b) and neg_ok and not bad) else 3


if __name__ == '__main__':
    sys.exit(main())
