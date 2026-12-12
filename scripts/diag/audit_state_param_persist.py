#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_state_param_persist.py — 全库静态审计：跨动作状态参数是否会被「非写入动作」覆盖

## 要治的问题（2026-12-13，用户报告符纸丢失后总结）
某些参数由**特定交互动作**写入非 0 值（如符纸 Param162/163/164 由 touch_drag6/7/8 写 1），
玩家交互后这些值应**跨动作保留**（真源 `_parameterUpdateFlag` 机制）。
但**大量其它动作的曲线把这个参数写成 0** ⇒ 播它们时状态被清掉。

我们此前的实现用「动作名匹配」决定要不要钉住 ⇒ 只在写入动作播放时才钉
⇒ 播其它动作时不钉 ⇒ 状态丢失。

## 本脚本做什么（纯静态，不需要浏览器）
对每个模型：
1. 扫全部 motion3，统计每个参数：
   · `writers`：把它写成**非 0** 的动作集合
   · `clearers`：把它写成 **0** 的动作集合（且该动作不是 writer）
2. 若 `writers` 非空且 `clearers` 非空 ⇒ 这是**跨动作状态参数**，播 clearer 时会丢状态
3. 输出全库统计 + 按风险排序的清单

## 判据
`writers` 非空 ⇒ 该参数需要「状态位」语义（置位后一直钉住），
不能靠「动作名匹配」。

## 用法
```
py -3 scripts/diag/audit_state_param_persist.py                 # 全库汇总
py -3 scripts/diag/audit_state_param_persist.py --model <名>    # 单模型明细
py -3 scripts/diag/audit_state_param_persist.py --json out.json # 落盘
"""
import glob
import json
import os
import re
import sys
from collections import defaultdict

R = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(R, 'Output', 'Live2D')
BEHAV = os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 交互类动作前缀（真源 INTERACTIVE）
INTERACTIVE = re.compile(r'^(touch_drag|touch_idle|touch_head|touch_body|touch_special)')
IDLE_RE = re.compile(r'^idle\d*$')


def curve_pairs(seg):
    """解析 motion3 Segments（混合数组），返回 [(t, v), ...]。"""
    out = []
    i, n = 0, len(seg)
    while i + 1 < n:
        t, v = seg[i], seg[i + 1]
        if isinstance(t, (int, float)) and isinstance(v, (int, float)):
            out.append((t, v))
        if i + 2 < n and isinstance(seg[i + 2], (int, float)) and seg[i + 2] in (0, 1, 2, 3):
            tp = seg[i + 2]
            i += 3
            if tp == 1:
                i += 6
            elif tp in (2, 3):
                i += 1
        else:
            i += 2
    return out


def scan_model(mdir):
    """返回 {param: {'writers': set, 'clearers': set, 'endvals': {grp: v}}}"""
    info = defaultdict(lambda: {'writers': set(), 'clearers': set(), 'endvals': {}})
    files = glob.glob(os.path.join(mdir, '*.motion3.json'))
    for f in files:
        grp = os.path.basename(f).replace('.motion3.json', '')
        try:
            j = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for c in (j.get('Curves') or []):
            if c.get('Target') != 'Parameter':
                continue
            pid = c.get('Id')
            if not pid:
                continue
            pairs = curve_pairs(c.get('Segments') or [])
            if not pairs:
                continue
            endv = pairs[-1][1]
            mx = max(abs(v) for _, v in pairs)
            rec = info[pid]
            rec['endvals'][grp] = endv
            if mx > 1e-6:
                rec['writers'].add(grp)
            else:
                rec['clearers'].add(grp)
    return info


def main():
    argv = sys.argv[1:]
    only = None
    if '--model' in argv:
        only = argv[argv.index('--model') + 1]
    out_json = None
    if '--json' in argv:
        out_json = argv[argv.index('--json') + 1]

    models = sorted(d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d)))
    if only:
        models = [m for m in models if m == only]

    print('扫描模型数:', len(models))
    print()

    all_risky = {}
    tot_params = 0
    tot_risky = 0
    per_model = {}

    for m in models:
        mdir = os.path.join(L2D, m, 'motion')
        if not os.path.isdir(mdir):
            continue
        info = scan_model(mdir)
        # 🔴 2026-12-13 收紧判据（第一版太宽，把 All_X/ParamAngleX 等每帧被物理/视线
        #    重写的参数也报了出来，全库 310 个噪声）。
        #    与 build_l2d_behavior.py:643-659 用同一判据：
        #      · writer 必须是**交互类动作**（touch_drag/touch_idle/touch_head/...）
        #      · 且该参数**不能被任何 idle* 动作写成非 0**
        #        （idle 写非 0 ⇒ 它是待机组自己的形态参数，不是跨动作状态）
        idle_nonzero = set()
        for pid, rec in info.items():
            for grp, ev in rec['endvals'].items():
                if IDLE_RE.match(grp) and abs(ev) > 1e-6:
                    idle_nonzero.add(pid)
        risky = {}
        for pid, rec in info.items():
            tot_params += 1
            if pid in idle_nonzero:
                continue          # idle 会写非 0 ⇒ 不是跨动作状态量
            w_all, c = rec['writers'], rec['clearers']
            w = {g for g in w_all if INTERACTIVE.match(g)}   # writer 必须是交互动作
            if not w:
                continue
            cl = c - w_all
            if cl:
                risky[pid] = {
                    'writers': sorted(w),
                    'clearerN': len(cl),
                    'clearers': sorted(cl)[:8],
                    'endvals': {k: rec['endvals'][k] for k in sorted(w)},
                }
                tot_risky += 1
        if risky:
            all_risky[m] = risky
            per_model[m] = len(risky)

    print('=== 全库汇总 ===')
    print('  参数总数（去重前）:', tot_params)
    print('  跨动作状态参数（有 writer 且会被 clearer 清零）:', tot_risky)
    print('  涉及模型数:', len(all_risky))
    print()

    print('=== 按风险模型排序（状态参数个数）===')
    for m, n in sorted(per_model.items(), key=lambda x: -x[1])[:20]:
        print('  %-24s %d 个' % (m, n))
    print()

    if only and only in all_risky:
        print('=== %s 明细 ===' % only)
        for pid, r in sorted(all_risky[only].items()):
            print('  %-22s writers=%-40s 会被 %d 个动作清零' % (
                pid, ','.join(r['writers'])[:40], r['clearerN']))
            print('      末值=%s' % r['endvals'])
            print('      清零动作样例: %s' % ','.join(r['clearers']))
        print()

    # 与 l2d_behavior 的 stateParams 对照：哪些没被识别出来
    print('=== 与 l2d_behavior.stateParams 对照 ===')
    miss = []
    for m in models:
        bp = os.path.join(BEHAV, m + '.json')
        if not os.path.isfile(bp):
            continue
        try:
            beh = json.load(open(bp, encoding='utf-8'))
        except Exception:
            continue
        sp = beh.get('stateParams') or {}
        risky = all_risky.get(m) or {}
        for pid in risky:
            if pid not in sp:
                miss.append((m, pid, risky[pid]['writers'], risky[pid]['clearerN']))
    print('  静态扫出「需要状态位」但 behavior 未收录的参数: %d 个' % len(miss))
    for m, pid, w, cn in miss[:20]:
        print('    %-22s %-20s writers=%-30s 会被 %d 个动作清零' % (m, pid, ','.join(w)[:30], cn))

    if out_json:
        with open(out_json, 'w', encoding='utf-8', newline='\n') as f:
            json.dump({'models': all_risky, 'totParams': tot_params,
                       'totRisky': tot_risky, 'miss': miss},
                      f, ensure_ascii=False, indent=1)
        print()
        print('已落盘:', out_json)

    return 0


if __name__ == '__main__':
    sys.exit(main())
