#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_stateparam_valuechain.py — 6.6 静态取值链验证（运行时 type 判定的数据可达性）

## 目标
在动页面代码前，先证明这条链每一级都能取到值：
```
① 页面行（ship_l2d_map[model]）有 draw / at.action / type
② 行的 at.action 能在 l2d_behavior.motions 里找到
③ 该 motion 的 endState 有参数名 → 末值
④ 行的 type ∈ 白名单 {2,5,7,8,10,13,14,15}
⇒ 该 endState 里的参数（末值非 0）需要状态位
```
逐级打印实际值，不猜。

## 用法
py -3 scripts/diag/verify_stateparam_valuechain.py --model feiteliekaer_4
"""
import json
import os
import sys

R = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WHITELIST = {2, 5, 7, 8, 10, 13, 14, 15}


def load(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def main():
    argv = sys.argv[1:]
    model = argv[argv.index('--model') + 1] if '--model' in argv else 'feiteliekaer_4'

    lm = load(os.path.join(R, 'Output', 'gallery_v2', 'ship_l2d_map.json')) or {}
    rows = lm.get(model) or []
    beh = load(os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior', model + '.json')) or {}
    motions = beh.get('motions') or {}
    sp = beh.get('stateParams') or {}

    print('模型:', model)
    print('① 页面行数:', len(rows))
    if not rows:
        print('  ❌ 无行数据')
        return 1
    print('   字段样例:', sorted(rows[0].keys()))

    # ② 逐行：取 at.action → motions
    print()
    print('② 行 → at.action → motions 命中率')
    hit = miss = no_param = 0
    derived = {}      # 参数名 → 来自哪些 (draw, action, type)
    for r in rows:
        if not isinstance(r, dict):
            continue
        at = r.get('at') or {}
        act = at.get('action') or r.get('action')
        if not act:
            continue
        acts = act if isinstance(act, list) else [act]
        for a in acts:
            if not isinstance(a, str):
                continue
            m = motions.get(a)
            if m:
                hit += 1
                t = at.get('type')
                # 🔴 2026-12-13 审核更正（audit-valuechain）：
                #    **一行只绑一个 parameter**（SIREN 的 `m.parameterName` 是单值）。
                #    旧版把 `motion.endState` 的**全集**（100+ 参数）当成「该行的参数」，
                #    这是语义错位 —— 107 行里只有 2 行带 param（touch_drag49/50），
                #    而这两行的 endState[param] 非零数为 0。
                #    ⇒ 只取行自己的 param，取不到就跳过。
                pid = r.get('param') or r.get('parameter')
                if not pid or pid == 'empty':
                    no_param += 1
                    continue
                if t in WHITELIST:
                    val = (m.get('endState') or {}).get(pid)
                    if isinstance(val, (int, float)) and abs(val) > 1e-6:
                        derived.setdefault(pid, []).append(
                            (r.get('draw'), a, t, val))
            else:
                miss += 1
    print('   命中 %d / 未命中 %d / 行无 param（跳过）%d' % (hit, miss, no_param))

    # ③ 推导出的参数集 vs behavior.stateParams
    print()
    print('③ 推导出的「需要状态位」参数数:', len(derived))
    print('   behavior.stateParams 键数:', len(sp))
    only_derived = sorted(set(derived) - set(sp))
    only_sp = sorted(set(sp) - set(derived))
    both = sorted(set(derived) & set(sp))
    print('   两边都有:', len(both))
    print('   只在推导里（stateParams 漏的）:', len(only_derived))
    for x in only_derived[:12]:
        print('     %-22s ← %s' % (x, derived[x][0]))
    print('   只在 stateParams 里（推导不到）:', len(only_sp))
    for x in only_sp[:8]:
        print('     ', x)

    # ④ 符纸抽查
    print()
    print('④ 符纸抽查')
    for pid in ('Param162', 'Param163', 'Param164'):
        d = derived.get(pid)
        print('   %-10s derived=%s  inStateParams=%s' % (
            pid, ('是 ' + str(d[:2])) if d else '否', pid in sp))

    return 0


if __name__ == '__main__':
    sys.exit(main())
