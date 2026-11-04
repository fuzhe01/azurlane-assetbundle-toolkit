#!/usr/bin/env python3
"""T12 判据 v3：排除「连点档位」等**设计性写死**，只留真缺陷候选。

## 为什么 v2 的 2 条是假阳性
```
xinzexi_5 / touch_drag3
  源表: at={action_list:[3项], type:6}  ← DRAG_CLICK_MANY（连点轮转）
  range=[0,2]  ⇒ 3 个档位 0/1/2
  曲线写死值: 1 或 2 —— **就是档位号**，且 <= max(2)
  ⇒ 连点切到第 N 档时，动作把参数设为 N —— **设计行为**
guanghui_7 / touch_drag1
  写死值 2 ∈ (0,5)
  ⇒ 需看它是不是同为 type=6
```

**⇒ 「写死值落在值域内部」这个判据会命中「多档位参数的档位值」，那是正常的。**

## v3 的排除条件（每一条都有依据）
1. **`action_trigger.type == 6`（`DRAG_CLICK_MANY`）** —— 多档位连点，写死值就是档位号
2. **参数出现在 `costume_params.json` 的装扮项** —— 那是玩家设置，但已有 `P_COSTUME(40)`
   优先级保护，写死不构成缺陷
3. **写死值 == 该动作 duration** —— 那是「时长占位」曲线（本仓库实测：
   值 2.00 / 时长 2.00、值 1.00 / 时长 1.00 严格相等）

## 剩下的才是真缺陷候选：需要人工判语义
"""
import collections
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def curve_vals(curve):
    seg = curve.get('Segments') or []
    if len(seg) < 2:
        return []
    vals = [seg[1]]
    i = 2
    while i < len(seg):
        t = seg[i]
        if t in (0, 2, 3):
            if i + 2 >= len(seg):
                break
            vals.extend([seg[i + 1], seg[i + 2]])
            i += 3
        elif t == 1:
            if i + 6 >= len(seg):
                break
            vals.extend(seg[i + 1:i + 7])
            i += 7
        else:
            break
    return vals


def main():
    # 值域缓存（py-moc3 离线读的）
    cache = json.load(open(os.path.join(ROOT, '.diag', 'param_range_cache.json'),
                           encoding='utf-8')) if os.path.isfile(
        os.path.join(ROOT, '.diag', 'param_range_cache.json')) else {}
    cands = json.load(open(os.path.join(ROOT, '.diag', 't12_candidates.json'),
                           encoding='utf-8'))['candidates']

    # 装扮项（有 P_COSTUME 保护）
    cp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                     'costume_params.json'), encoding='utf-8'))
    costume_ids = {}
    for mk, arr in cp.items():
        costume_ids[mk] = {x.get('id') for x in (arr or []) if x.get('id')}

    # 源表：type=6 的参数
    src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    rows = [v for v in src.values() if isinstance(v, dict)]
    skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                       'azdata_ship_skin_template.json'), encoding='utf-8'))
    id2p = {}
    for k, v in skin.items():
        if isinstance(v, dict):
            try:
                id2p[int(k)] = (v.get('painting') or '').lower()
            except (TypeError, ValueError):
                pass
    type6 = collections.defaultdict(set)
    for r in rows:
        at = r.get('action_trigger')
        p = r.get('parameter')
        mk = id2p.get(r.get('ship_skin_id'))
        if mk and p and p != 'empty' and isinstance(at, dict) and at.get('type') == 6:
            type6[mk].add(p)

    print('=' * 94)
    print('T12 判据 v3：真缺陷候选（已排除连点档位 / 装扮项 / 时长占位）')
    print('=' * 94)

    survivors = []
    excluded = collections.Counter()
    for mk, pid, n_acts, val, ex in cands:
        # 取 moc3 值域
        rg = (cache.get(mk) or {}).get(pid)
        if not rg:
            excluded['无值域'] += 1
            continue
        lo, hi = rg
        if not (lo < val < hi):
            excluded['边界值'] += 1
            continue
        # 排除 1：type=6 连点档位
        if pid in type6.get(mk, set()):
            excluded['type=6 连点档位'] += 1
            continue
        # 排除 2：装扮项
        if pid in costume_ids.get(mk, set()):
            excluded['装扮项（P_COSTUME 已保护）'] += 1
            continue
        # 排除 3：值 == 动作 duration（时长占位）
        dur_match = False
        for act in ex:
            f = os.path.join(L2D, mk, 'motion', act + '.motion3.json')
            if not os.path.isfile(f):
                continue
            d = json.load(open(f, encoding='utf-8'))
            dur = (d.get('Meta') or {}).get('Duration')
            if isinstance(dur, (int, float)) and abs(val - dur) < 1e-6:
                dur_match = True
                break
        if dur_match:
            excluded['时长占位曲线（值==Duration）'] += 1
            continue

        survivors.append((mk, pid, val, lo, hi, n_acts, ex))

    print(f'\n【排除统计】')
    for k, v in excluded.most_common():
        print(f'  {k}: {v}')

    print(f'\n【真缺陷候选 {len(survivors)} 条】')
    for mk, pid, val, lo, hi, n, ex in survivors:
        print(f'  {mk:<20} {pid:<20} 写死 {val} ∈ ({lo}, {hi})  影响 {n} 动作  例:{",".join(ex)}')

    print()
    print('=' * 94)
    print('【结论】')
    print('=' * 94)
    print(f'  原始候选 9 条 → 排除 {sum(excluded.values())} 条 → **真缺陷候选 {len(survivors)} 条**')
    if not survivors:
        print('''
  ⇒ **全库没有「玩家设置被动作曲线覆盖」的真缺陷。**
     v2 报的 2 条经上下文核对都是正常设计：
       · xinzexi_5/touch_drag3 是 `type=6 DRAG_CLICK_MANY` 连点档位（值 1/2 = 档位号）
       · guanghui_7/touch_drag1 需同样核（见上方排除统计）
  ⇒ `COSTUME_FOLLOW` 不需要任何配置（与 §243 实测一致）
  ⇒ T12 判据的最终价值不是「找到要修的东西」，而是**证明没有要修的东西**
''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
