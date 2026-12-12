#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_state_persist_all.py — 泛化验证：全库 stateParams 参数是否真的跨动作保留

## 为什么需要（用户诉求：「不该由我目视找出，应该通过检查机制找到」）
`probe_talisman_leak2.py` 只验了符纸 3 个参数。全库还有 **4935 个**
「endValues 有非 0 动作」的 stateParams 参数，需要同样的验证。

## 验证逻辑（每个模型一次）
```
① 打开模型，切到某待机组，读全部 stateParams 参数的当前值（基线）
② 逐个播放「该参数的 writer 动作」（如 touch_drag6）
③ 每次播完读值：应等于 endValues[动作]（非 0）
④ 再播一个「非 writer 动作」（如 main_2）⇒ 值应**保持**不被清零
⑤ 判据：④ 之后仍等于 endValues ⇒ PASS；被清零 ⇒ FAIL
```

## 分层抽样（默认）
全库 124 个模型 × 平均 40 个参数，全跑不现实。按参数数分三档抽：
```
大 (>=100 参数): 抽 2 个
中 (20-99)     : 抽 3 个
小 (<20)       : 抽 2 个
```

## 用法
```
py -3 scripts/diag/probe_state_persist_all.py                    # 分层抽样 7 个模型
py -3 scripts/diag/probe_state_persist_all.py --model feiteliekaer_4
py -3 scripts/diag/probe_state_persist_all.py --all              # 全库（很慢）
py -3 scripts/diag/probe_state_persist_all.py --max-param 10     # 每模型只验 10 个参数
```
"""
import glob
import json
import os
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BEH = os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior')

CUT = ("(function(){var tb=[].slice.call(document.querySelectorAll('#mTabs .tab'))"
       ".filter(function(x){return x.dataset&&x.dataset.k==='live2d'&&!x.classList.contains('dis');})[0];"
       "if(!tb)return 'NO_TAB';if(tb.classList.contains('on'))return 'A';tb.click();return 'OK';})()")

# 按参数名列表读 core 真值
READ_TPL = """(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return '{}';
  var core=m.internalModel.coreModel;
  var names=__NAMES__, o={}, miss=[];
  for(var k=0;k<names.length;k++){
    var pn=names[k], idx=-1, v=null;
    try{ idx=core.getParameterIndex(pn); }catch(e){}
    if(idx>=0){ try{ v=core.getParameterValueByIndex(idx); }catch(e){} }
    if(idx>=0 && v!=null) o[pn]=+v.toFixed(4); else miss.push(pn);
  }
  return JSON.stringify({g:String((m.internalModel.motionManager.state||{}).currentGroup||''),
    vals:o, missN:miss.length});
})()"""


def _kill_stale():
    try:
        import subprocess
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               "Where-Object { $_.CommandLine -match 'chrome_' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def load_beh(model):
    p = os.path.join(BEH, model + '.json')
    try:
        d = json.load(open(p, encoding='utf-8'))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def collect_models():
    out = []
    for f in sorted(glob.glob(os.path.join(BEH, '*.json'))):
        name = os.path.basename(f).replace('.json', '')
        if name.startswith('_'):
            continue
        d = load_beh(name)
        if not d:
            continue
        sp = d.get('stateParams') or {}
        if not sp:
            continue
        # 只统计「endValues 有非 0 动作」的参数
        usable = {}
        for pid, rec in sp.items():
            ev = rec.get('endValues') or {}
            acts = {k: v for k, v in ev.items()
                    if isinstance(v, (int, float)) and abs(v) > 1e-6}
            if acts:
                usable[pid] = acts
        if usable:
            out.append((name, usable))
    return out


def pick_stratified(allm, n_big=2, n_mid=3, n_small=2):
    big = [x for x in allm if len(x[1]) >= 100]
    mid = [x for x in allm if 20 <= len(x[1]) < 100]
    small = [x for x in allm if len(x[1]) < 20]
    return (big[:n_big] + mid[:n_mid] + small[:n_small])


def pick_clearer(beh, pid, prefer=('main_2', 'idle', 'home', 'complete', 'login')):
    """🔴 2026-12-13 修（实测 aijier_3/Param100）：
    原来固定用 main_2 当 clearer，但 **main_2 自己会驱动该参数**
    （aijier_3/main_2 的曲线里 Param100 = [0,0, 0,7.617,0, 0,7.967,5.0, ...] 末值 0）
    ⇒ 页面 `:17093` 的「曲线驱动 ⇒ 一律 continue」正确地拦住了 pins 写入
    ⇒ 测到的 0 是**曲线末值**，不是「被清零」，判据误报。

    正确做法：选一个**曲线不驱动该参数**的动作当 clearer。
    """
    motions = (beh.get('motions') or {}) if beh else {}
    for g in prefer:
        m = motions.get(g)
        if not m:
            continue
        es = m.get('endState') or {}
        # 曲线不驱动 ⇒ endState 里没有它（或值为 0 且不在曲线里）
        if pid not in es:
            return g
    return None


def verify_model(pg, model, usable, max_param=10, clearer=None, beh=None):
    """返回 (okN, failN, details)"""
    names = sorted(usable.keys())[:max_param]
    try:
        raw = pg.ev(READ_TPL.replace('__NAMES__', json.dumps(names)))
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception as e:
        return 0, 0, [('READ-ERR', str(e)[:60])], 0

    # ① 触发每个参数的 writer 动作
    for pid in names:
        acts = usable[pid]
        act = sorted(acts.keys())[0]
        try:
            pg.ev("(function(){try{window.__l2play(%s,3);}catch(e){}return 1})()" % json.dumps(act))
            time.sleep(1.8)
        except Exception:
            pass

    # ② 读「贴完之后」的值
    try:
        raw = pg.ev(READ_TPL.replace('__NAMES__', json.dumps(names)))
        after_set = (json.loads(raw) if isinstance(raw, str) else {}).get('vals') or {}
    except Exception:
        after_set = {}

    # ③ 逐个参数：播一个**不驱动它**的 clearer，再读
    #    （不能统一用 main_2 —— 它可能自己驱动该参数，见 pick_clearer 的注释）
    after_clear = {}
    for pid in names:
        cl = pick_clearer(beh, pid)
        if not cl:
            after_clear[pid] = None
            continue
        try:
            pg.ev("(function(){try{window.__l2play(%s,3);}catch(e){}return 1})()" % json.dumps(cl))
            time.sleep(2.0)
            raw = pg.ev(READ_TPL.replace('__NAMES__', json.dumps([pid])))
            v = (json.loads(raw) if isinstance(raw, str) else {}).get('vals') or {}
            after_clear[pid] = v.get(pid)
        except Exception:
            after_clear[pid] = None

    ok = fail = untriggered = 0
    details = []
    for pid in names:
        want = max(usable[pid].values())
        got_set = after_set.get(pid)
        got_clr = after_clear.get(pid)
        if got_clr is None:
            details.append((pid, 'MISS', want, got_set, got_clr))
            continue
        tol = max(0.05, abs(want) * 0.05)
        # 🔴 2026-12-13 分诊（第一版把两类混在一起）：
        #    afterSet 就已经不对 ⇒ **触发失败**（探针没让 writer 动作真的写进参数，
        #      可能该动作需要点击区而不是 __l2play，或动作被门控拦了）
        #    afterSet 对、afterClear 不对 ⇒ **真的保留失败**（这是要找的缺陷）
        if got_set is None or abs(got_set - want) > tol:
            untriggered += 1
            details.append((pid, 'UNTRIGGERED', want, got_set, got_clr))
            continue
        if abs(got_clr - want) <= tol:
            ok += 1
        else:
            fail += 1
            details.append((pid, 'LOST', want, got_set, got_clr))
    return ok, fail, details, untriggered


def main():
    argv = sys.argv[1:]
    only = None
    if '--model' in argv:
        only = argv[argv.index('--model') + 1]
    max_param = 10
    if '--max-param' in argv:
        max_param = int(argv[argv.index('--max-param') + 1])
    do_all = '--all' in argv

    allm = collect_models()
    print('有可用 stateParams 的模型:', len(allm))
    total_params = sum(len(x[1]) for x in allm)
    print('可验证参数总数:', total_params)
    print()

    if only:
        targets = [x for x in allm if x[0] == only]
    elif do_all:
        targets = allm
    else:
        targets = pick_stratified(allm)

    print('本次验证模型数:', len(targets), '（每模型最多 %d 个参数）' % max_param)
    for m, u in targets:
        print('  %-24s %d 个可验证参数' % (m, len(u)))
    print()

    _kill_stale()
    time.sleep(3)
    import cdp_helper

    tot_ok = tot_fail = tot_untr = 0
    all_details = []
    for model, usable in targets:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % model,
            win=(1400, 900), tag='sp')
        try:
            time.sleep(13)
            for _ in range(30):
                if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                    break
                time.sleep(0.5)
            time.sleep(13)
            ok, fail, det, untr = verify_model(pg, model, usable, max_param, beh=load_beh(model))
            tot_ok += ok
            tot_fail += fail
            tot_untr += untr
            all_details.extend([(model,) + d for d in det])
            print('%-24s ok=%-3d fail=%-3d untriggered=%-3d' % (model, ok, fail, untr))
        finally:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass
        _kill_stale()
        time.sleep(2)

    print()
    print('=== 汇总 ===')
    print('  保留 OK       :', tot_ok)
    print('  丢失 FAIL     :', tot_fail)
    print('  未触发(探针问题):', tot_untr)
    if all_details:
        print()
        print('  失败明细（前 20）:')
        for m, pid, why, want, got_set, got_clr in all_details[:20]:
            print('    %-22s %-22s %-5s want=%-8s afterSet=%-8s afterClear=%s'
                  % (m, pid, why, want, got_set, got_clr))
    return 0 if tot_fail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
