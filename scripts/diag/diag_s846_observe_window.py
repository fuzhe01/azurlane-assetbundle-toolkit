#!/usr/bin/env python3
"""S846 复现评估器的观测时机，判定 7 条 FAIL 是产品问题还是判据问题。

## 已确证的反差（S845 vs S844）
```
S845（我的探针）：play(trig) → 等 4.0s → 直接读 core
  suweiaitongmeng_3 touch_drag1/15/2   core = 0 / 0 / 0   ✅ 全部等于期望 0
  baifeng_2         touch_drag9        core = 0           ✅
  ougen_8 KissShow  touch_idle24       core = 0           ✅
S844（评估器）：play(trig) → wait_until(回待机) → +0.4s → 读
  同样这些条目全部报非零 ⇒ FAIL
⇒ **差异只在「是否先等回落待机」这一步**
```

## 唯一能解释的机制
```
评估器的 `wait_until(ob.group, is_idle_group)` —— 一旦组名变成 idle* 就返回
但此时 **动作可能还在播最后一帧**（motionManager.state.currentGroup 已切到 idle，
而 action 的实际收尾写入还没发生）⇒ +0.4s 读到的是**过渡中**的值。
另一路径：回了待机后 **idle 曲线接管该参数** ⇒ 读到待机曲线值（非动作写的值）。
```

## 判据（同一条目、两种观测时机、同一会话内对照）
```
T1 play(trig) → 4.0s 后读            （S845 口径）
T2 play(trig) → 等回待机 → +0.4s 读  （S844 口径）
T3 play(trig) → 等回待机 → +2.5s 读  （更长的稳定窗口）
⇒ 若 T1 == 期望 而 T2 != 期望 而 T3 == 期望
   ⇒ **评估器窗口太短**，产品正确
⇒ 若 T1 对、T2/T3 都错 ⇒ 回待机后确实被曲线改回 ⇒ 得看真源是否也该如此
```

用法：py -3 scripts/diag/diag_s846_observe_window.py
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

CASES = [
    ('suweiaitongmeng_3', 'touch_drag5', 'touch_drag1', 0.0),
    ('suweiaitongmeng_3', 'touch_drag5', 'touch_drag15', 0.0),
    ('suweiaitongmeng_3', 'touch_drag6', 'touch_drag2', 0.0),
    ('baifeng_2', 'touch_drag19', 'touch_drag9', 0.0),
    ('ougen_8', 'touch_idle24', 'KissShow', 0.0),
    ('ougen_8', 'touch_idle24', 'ButtHeart1', 0.0),
]

# 一次 Promise 内跑完三个观测口径，避免跨调用时序差
JS = r"""(()=>{return new Promise(function(res){
  const t=ms=>new Promise(r=>setTimeout(r,ms));
  (async()=>{
  try{
    const c=window.__l2CoreRef&&window.__l2CoreRef();
    if(!c) return res(JSON.stringify({err:'NO_CORE'}));
    const PID='PIDV', TRIG='TRIGV';
    const rd=()=>{ try{ const i=c.getParameterIndex(PID);
      return i>=0? +c.getParameterValueByIndex(i).toFixed(4):null; }catch(e){return null} };
    const grp=()=>{ try{ const s=window.__l2StateData&&window.__l2StateData();
      return String((s&&s.actionName)||''); }catch(e){return ''} };
    const isIdle=g=>{ const s=String(g||''); return s==='idle'||/^idle\d+$/.test(s); };
    const out={};

    /* 统一起点：回待机 */
    window.__l2play('idle'); await t(1500);
    out.base = rd();

    /* ── T1：play → 4.0s 直接读 ── */
    window.__l2play(TRIG);
    await t(4000);
    out.T1 = {v:rd(), g:grp()};

    /* 回待机再做 T2/T3 */
    window.__l2play('idle'); await t(2000);
    out.base2 = rd();

    /* ── T2：play → 等回待机 → +0.4s ── */
    window.__l2play(TRIG);
    const t0=performance.now();
    let sawIdleAt=null;
    while(performance.now()-t0 < 8000){
      await t(80);
      if(isIdle(grp())){ sawIdleAt=+(performance.now()-t0).toFixed(0); break; }
    }
    await t(400);
    out.T2 = {v:rd(), g:grp(), idle_at_ms:sawIdleAt};

    /* ── T3：继续等 2.5s 再读 ── */
    await t(2500);
    out.T3 = {v:rd(), g:grp()};

    res(JSON.stringify(out));
  }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
  })();
});})()"""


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
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s846')
    rows = []
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败', secs)
            return 2
        cur = None
        print('%-18s %-14s %-6s %-9s %-9s %-9s %s'
              % ('model', 'param', '期望', 'T1(4s)', 'T2(回待机+.4s)', 'T3(+2.5s)', '判定'))
        print('-' * 96)
        for model, trig, pid, expect in CASES:
            if model != cur:
                tgt = BASE + '?ship=' + model
                pg.cmd('Page.navigate', {'url': tgt})
                t0 = time.time()
                while time.time() - t0 < 90:
                    time.sleep(0.5)
                    if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                             "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                        break
                if not wait_model(pg):
                    print('✗ %s 未就绪' % model)
                    continue
                pg.detach_frames(fps=60)
                pg.require_frames(seconds=1.0)
                cur = model
            raw = pg.ev(JS.replace('PIDV', pid).replace('TRIGV', trig))
            try:
                d = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                d = {}
            if d.get('err'):
                print('%-18s %-14s ERR %s' % (model, pid, d['err']))
                continue
            t1 = (d.get('T1') or {}).get('v')
            t2 = (d.get('T2') or {}).get('v')
            t3 = (d.get('T3') or {}).get('v')
            def ok(v):
                return v is not None and abs(float(v) - expect) <= 0.02
            if ok(t1) and not ok(t2) and ok(t3):
                concl = '★ 评估器窗口太短（T1/T3 对，T2 错）'
            elif ok(t1) and ok(t2) and ok(t3):
                concl = '三口径都对 ⇒ S844 那次的采样更早'
            elif ok(t1) and not ok(t2) and not ok(t3):
                concl = '回待机后曲线改回 ⇒ 需查真源是否同义'
            elif not ok(t1):
                concl = 'T1 就错 ⇒ 产品真缺陷'
            else:
                concl = '混合'
            print('%-18s %-14s %-6s %-9s %-9s %-9s %s'
                  % (model, pid, expect, t1, t2, t3, concl))
            rows.append(dict(model=model, trig=trig, param=pid, expect=expect,
                             base=d.get('base'), T1=t1, T2=t2, T3=t3,
                             idle_at=(d.get('T2') or {}).get('idle_at_ms'), concl=concl))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print('\n' + '=' * 96)
    fixed = [r for r in rows if '窗口太短' in r['concl']]
    realdef = [r for r in rows if '真缺陷' in r['concl']]
    print('结论汇总：窗口问题 %d 条 / 真缺陷 %d 条 / 其它 %d 条'
          % (len(fixed), len(realdef), len(rows) - len(fixed) - len(realdef)))
    print('=' * 96)
    json.dump(rows, open(os.path.join(_ROOT, '.diag', 's846_observe_window.json'),
                         'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: .diag/s846_observe_window.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
