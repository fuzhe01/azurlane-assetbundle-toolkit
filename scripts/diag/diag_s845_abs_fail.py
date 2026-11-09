#!/usr/bin/env python3
"""S845 判定剩余 7 条 FAIL：全是 `op=absolute` 且观测非零（期望 0 却留旧值）。

## 7 条的共同形态（S844 实测）
```
040@baifeng_2         touch_drag9  abs 0   → 观测 8.7003
065@ougen_8           ButtHeart1   abs 12  → 观测 11.7334
066@ougen_8           ButtHeart1   abs 0   → 观测 12.0
070@ougen_8           KissShow     abs 0   → 观测 7.0
044@suweiaitongmeng_3 touch_drag1  abs 0   → 观测 1.0
045@suweiaitongmeng_3 touch_drag15 abs 0   → 观测 1.0
058@suweiaitongmeng_3 touch_drag2  abs 0   → 观测 1.0
⇒ 全为 **mode=2 绝对写**，全为「期望 0 但读到旧的非零值」
⇒ 高度指向同一机制：**写 0 被跳过**（值未变门 / 曲线让路 / pins 残留）
```

## 三个候选（用 put 拦截 + commit 采样区分）
```
H1 「值已达目标就不写」门：commit 里 `if(值已等于目标) skip`
   ⇒ 但这里目标是 0，core 是 1 ⇒ 值不等 ⇒ 不该被跳过
H2 `stateApply` 的曲线让路：该参数被当前动作曲线驱动 ⇒ pins 不写
   ⇒ 判据：查 motion_curve_sets 里该动作是否含该参数
H3 `_listenerApplyFor` 根本没被调到（通道/名字不匹配）
   ⇒ 判据：__l2ListenerApplied 计数器增量 + put 拦截记录
```

## 判据
对每条：① 曲线表是否驱动该参数 ② put 有无记录 ③ 计数器有无增长。

用法：py -3 scripts/diag/diag_s845_abs_fail.py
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
CURVES = os.path.join(_ROOT, 'Output', 'gallery_v2', 'motion_curve_sets.json')

# (model, trigger, param, expect, 曲线表里的动作组名)
CASES = [
    ('suweiaitongmeng_3', 'touch_drag5', 'touch_drag1', 0.0, 'touch_drag5'),
    ('suweiaitongmeng_3', 'touch_drag5', 'touch_drag15', 0.0, 'touch_drag5'),
    ('suweiaitongmeng_3', 'touch_drag6', 'touch_drag2', 0.0, 'touch_drag6'),
    ('baifeng_2', 'touch_drag19', 'touch_drag9', 0.0, 'touch_drag19'),
    ('ougen_8', 'touch_idle11', 'ButtHeart1', 12.0, 'touch_idle11'),
    ('ougen_8', 'touch_idle24', 'ButtHeart1', 0.0, 'touch_idle24'),
    ('ougen_8', 'touch_idle24', 'KissShow', 0.0, 'touch_idle24'),
]


def static_check():
    """不启动浏览器：查曲线表是否驱动该参数。"""
    print('=' * 94)
    print('静态：曲线表是否驱动该参数（决定 §312 让路是否生效）')
    print('=' * 94)
    cv = json.load(open(CURVES, encoding='utf-8'))
    mp = json.load(open(MAP, encoding='utf-8'))
    out = []
    for model, trig, pid, expect, group in CASES:
        cset = set(cv.get(model, {}).get(group) or [])
        driven = pid in cset
        # 该行配置
        row = None
        for r in mp.get(model) or []:
            ss = r.get('state_sets') or {}
            if trig in ss:
                tp = r.get('param') or (r.get('action') if r.get('param_was_action') else None)
                if tp == pid:
                    row = r
                    break
        mode = (row or {}).get('state_modes', {}).get(trig) if row else None
        print('  %-18s %-14s trig=%-13s 期望=%-5s 曲线驱动=%-5s ss值=%s mode=%s'
              % (model, pid, trig, expect, driven,
                 (row or {}).get('state_sets', {}).get(trig), mode))
        out.append(dict(model=model, trig=trig, param=pid, expect=expect,
                        driven=driven, ss_val=(row or {}).get('state_sets', {}).get(trig),
                        mode=mode))
    return out


JS_ARM = r"""(()=>{try{
  const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe) return 'NO_REF';
  const st={calls:[],t0:performance.now()};
  const _put=pe.put.bind(pe);
  pe.put=function(pid,v,prio,blend,delayMs){
    try{ if(st.calls.length<5000)
      st.calls.push({pid:String(pid), v:isFinite(+v)?+(+v).toFixed(4):String(v), prio:prio}); }catch(e){}
    return _put(pid,v,prio,blend,delayMs);
  };
  st.restore=()=>{try{pe.put=_put;}catch(e){}};
  st.cnt0=(window.__l2ListenerApplied||0);
  window.__s845=st; return 'OK';
}catch(e){return 'EXC '+e}})()"""

JS_STOP = r"""(()=>{try{
  const st=window.__s845; if(!st) return 'NO_STATE';
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  const out={calls:st.calls, cnt_delta:(window.__l2ListenerApplied||0)-st.cnt0,
             pins:(window.__actionStatePinsByModel||{})['%s']||null,
             core:{}};
  for(const p of ['%s']){ try{ out.core[p]=c?+c.getParameterValueById(p).toFixed(4):null; }catch(e){} }
  /* 同时读几个相关参数，看是否被同族写者影响 */
  try{
    const all={};
    const pins=out.pins||{};
    for(const k in pins){ all[k]=c?+c.getParameterValueById(k).toFixed(4):null; }
    out.pin_values=all;
  }catch(e){}
  st.restore();
  return JSON.stringify(out);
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
    stat = static_check()

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s845')
    dyn = []
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败', secs)
            return 2
        print('\n' + '=' * 94)
        print('动态：put 拦截 + 计数器 + pins')
        print('=' * 94)
        cur_model = None
        for model, trig, pid, expect, group in CASES:
            if model != cur_model:
                tgt = BASE + '?ship=' + model
                pg.cmd('Page.navigate', {'url': tgt})
                t0 = time.time()
                while time.time() - t0 < 90:
                    time.sleep(0.5)
                    if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                             "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                        break
                if not wait_model(pg):
                    print('\n✗ %s 未就绪' % model)
                    continue
                pg.detach_frames(fps=60)
                pg.require_frames(seconds=1.0)
                cur_model = model
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.2)
            base = pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                         "return +c.getParameterValueById('%s').toFixed(4);}catch(e){return null}})()" % pid)
            pg.ev(JS_ARM)
            pr = pg.ev(JS_PLAY % trig)
            time.sleep(4.0)
            raw = pg.ev(JS_STOP % (model, pid))
            try:
                d = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                d = {}
            calls = [c for c in (d.get('calls') or []) if c.get('pid') == pid]
            grp = {}
            for c in calls:
                grp[c['v']] = grp.get(c['v'], 0) + 1
            core = (d.get('core') or {}).get(pid)
            pins = d.get('pins') or {}
            print('\n── %-18s %-14s trig=%-13s 期望=%s' % (model, pid, trig, expect))
            print('   基线=%s  play=%s  core末值=%s' % (base, pr, core))
            print('   put(该参数)=%d  分组=%s  计数器Δ=%s'
                  % (len(calls), json.dumps(grp, ensure_ascii=False), d.get('cnt_delta')))
            print('   pins[该参数]=%s   pins总数=%d' % (pins.get(pid), len(pins)))
            dyn.append(dict(model=model, trig=trig, param=pid, expect=expect,
                            baseline=base, core=core, put_n=len(calls), grp=grp,
                            cnt=d.get('cnt_delta'), pin=pins.get(pid), pins_n=len(pins)))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print('\n' + '=' * 94)
    print('判定表')
    print('=' * 94)
    print('%-18s %-14s %-6s %-6s %-6s %-8s %s'
          % ('model', 'param', '曲线', 'put_n', 'pin', 'core', '结论'))
    for s, d in zip(stat, dyn):
        if s['driven'] and d['put_n'] > 2:
            concl = '曲线驱动但 put 很多 ⇒ 让路未生效'
        elif s['driven'] and d['put_n'] <= 2:
            concl = '曲线驱动 + put 少 ⇒ §312 让路（设计行为）'
        elif not s['driven'] and d['put_n'] <= 2:
            concl = '★ 曲线不驱动却 put 少 ⇒ **真缺陷**（应写没写）'
        else:
            concl = '其它：查 pins 残留'
        print('%-18s %-14s %-6s %-6d %-6s %-8s %s'
              % (d['model'], d['param'], s['driven'], d['put_n'], d['pin'], d['core'], concl))

    json.dump({'static': stat, 'dynamic': dyn},
              open(os.path.join(_ROOT, '.diag', 's845_abs_fail.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n落盘: .diag/s845_abs_fail.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
