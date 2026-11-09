#!/usr/bin/env python3
"""S874 对照实验：证明 recorder 确实修好了短动作假红（而不是"本来就该全绿"）。

## 为什么必须做这个对照
```
S873 跑出 40/40 PASS。但这**不能证明 recorder 有效** ——
如果产品本来就对、旧判据也不红，那 recorder 是白改的。
⇒ 必须做「同一批条目 × 两种观测方式」的对照：
   T_OLD = wait_until(ob.group, lambda x: x in exp, timeout=2.0)   ← 旧判据
   T_NEW = 页面内 recorder 日志                                    ← 新判据
   若 T_OLD 在短动作上红、T_NEW 绿 ⇒ recorder 有效
   若两者都绿 ⇒ 旧判据在这批上不出问题（那 43 条的风险是推断，不是实测）
```

## 选取条目（最快的 5 条 + 1 条长动作作阳性对照）
```
gaoxiong_7        touch_idle3   0.68s   ← 最狠
wuqi_3            touch_drag12  0.92s
rangbaer_5        touch_idle2   0.97s
masaina_2         touch_idle1   1.05s
longwu_2          touch_idle1   1.08s
ankeikeqi_2       touch_drag3   9.58s   ← 长动作，两种判据都该绿
```

## 判据
```
· 若 >=1 条 T_OLD 红而 T_NEW 绿 ⇒ recorder 有实证价值 ✅
· 若 T_OLD 全绿 ⇒ 如实报告"旧判据在这批上未复现假红"（不夸大修复价值）
· 长动作必须两法都绿（回归对照）
```

用法：py -3 scripts/diag/ab_test_recorder.py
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
    ('gaoxiong_7', 'TouchIdle3', ['touch_idle3'], 0.68),
    ('wuqi_3', 'TouchIdle1', ['touch_drag12'], 0.92),
    ('rangbaer_5', 'TouchIdle2', ['touch_idle2'], 0.97),
    ('masaina_2', 'TouchIdle1', ['touch_idle1'], 1.05),
    ('longwu_2', 'TouchIdle1', ['touch_idle1'], 1.08),
    ('ankeleiqi_2', 'TouchDrag3', ['touch_drag3'], 9.58),
]

JS_ARM = r"""(()=>{try{
  window.__l2GL=[]; const t0=performance.now();
  if(window.__l2GLTimer) clearInterval(window.__l2GLTimer);
  window.__l2GLTimer=setInterval(()=>{
    try{ const s=window.__l2StateData&&window.__l2StateData();
         const g=String((s&&s.actionName)||'');
         const L=window.__l2GL;
         if(!L.length || L[L.length-1]!==g) L.push(g);
    }catch(e){}
  },16);
  return 1;}catch(e){return 0}})()"""

JS_STOP = r"""(()=>{try{ if(window.__l2GLTimer){clearInterval(window.__l2GLTimer);window.__l2GLTimer=null;}
  return JSON.stringify(window.__l2GL||[]);}catch(e){return '[]'}})()"""

JS_GROUP = r"""(()=>{try{const s=window.__l2StateData&&window.__l2StateData();
  return String((s&&s.actionName)||'');}catch(e){return null}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_FIRE = r"(()=>{try{return window.__l2FireTrigger? String(window.__l2FireTrigger('%s')) : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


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


def run_case(pg, model, area, exp, dur, use_recorder):
    """跑一次；use_recorder=False 时走旧判据（轮询瞬时值，2.0s）。"""
    url = BASE + '?ship=' + model
    pg.cmd('Page.navigate', {'url': url})
    t0 = time.time()
    while time.time() - t0 < 90:
        time.sleep(0.5)
        if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                 "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
            break
    if not wait_model(pg):
        return {'model': model, 'err': 'MODEL_NOT_READY'}
    pg.detach_frames(fps=60)
    try:
        pg.require_frames(seconds=1.0)
    except Exception:  # noqa: BLE001
        pass
    pg.ev(JS_PLAY % 'idle')
    time.sleep(1.6)

    if use_recorder:
        pg.ev(JS_ARM)
        pg.ev(JS_FIRE % area)
        # 等动作播完（给足 dur + 0.6s），再读日志
        end = time.time() + min(dur + 0.8, 11.0)
        while time.time() < end:
            time.sleep(0.2)
        raw = pg.ev(JS_STOP)
        try:
            log = json.loads(raw) if isinstance(raw, str) else []
        except Exception:  # noqa: BLE001
            log = []
        hit = [g for g in log if g in exp]
        return {'model': model, 'area': area, 'dur': dur, 'mode': 'recorder',
                'verdict': 'PASS' if hit else 'FAIL', 'log': log[:8],
                'hit': (hit[0] if hit else None)}
    else:
        # 旧判据：轮询 2.0s，每次读瞬时值
        pg.ev(JS_FIRE % area)
        t1 = time.time()
        got = None
        seq = []
        while time.time() - t1 < 2.0:
            g = pg.ev(JS_GROUP)
            seq.append(g)
            if isinstance(g, str) and g in exp:
                got = g
                break
            time.sleep(0.08)
        return {'model': model, 'area': area, 'dur': dur, 'mode': 'poll',
                'verdict': 'PASS' if got else 'FAIL', 'hit': got,
                'seq_tail': seq[-6:]}


def main():
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s874')
    rows = []
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败', secs)
            return 2
        for model, area, exp, dur in CASES:
            a = run_case(pg, model, area, exp, dur, use_recorder=False)
            b = run_case(pg, model, area, exp, dur, use_recorder=True)
            rows.append((a, b))
            print('\n── %-16s %-14s dur=%.2fs 期望=%s' % (model, area, dur, exp))
            print('   T_OLD(轮询2s) : %-5s hit=%-14r seq=%s'
                  % (a.get('verdict'), a.get('hit'), a.get('seq_tail')))
            print('   T_NEW(recorder): %-5s hit=%-14r log=%s'
                  % (b.get('verdict'), b.get('hit'), b.get('log')))
            if a.get('verdict') == 'FAIL' and b.get('verdict') == 'PASS':
                print('   ★ recorder 修好了这条（旧判据假红）')
            elif a.get('verdict') == b.get('verdict') == 'PASS':
                print('   两种判据都绿')
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    n_fix = sum(1 for a, b in rows
                if a.get('verdict') == 'FAIL' and b.get('verdict') == 'PASS')
    n_both = sum(1 for a, b in rows
                 if a.get('verdict') == 'PASS' and b.get('verdict') == 'PASS')
    n_bad = sum(1 for a, b in rows if b.get('verdict') != 'PASS')
    print('\n' + '=' * 84)
    print('汇总：recorder 修好 %d 条 / 两法都绿 %d 条 / recorder 仍红 %d 条（共 %d）'
          % (n_fix, n_both, n_bad, len(rows)))
    print('=' * 84)
    if n_fix == 0:
        print('⚠️ 如实说明：旧判据在这批条目上**未复现假红**')
        print('   ⇒ recorder 的价值是"降低对帧率的敏感性"，不是"修好了可观测的 bug"')
    json.dump([{'old': a, 'new': b} for a, b in rows],
              open(os.path.join(_ROOT, '.diag', 's874_ab.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: .diag/s874_ab.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
