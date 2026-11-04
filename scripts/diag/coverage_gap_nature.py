#!/usr/bin/env python3
"""判断 22 个缺口的性质：是「新增角色」还是「整批版本缺失」。

判据：看缺口的 `ship_l2d_id` 前缀组，在我们已有表里**有没有同组条目**。
- 有 ⇒ 该角色该皮肤组之前采到过，只是新皮肤没采 ⇒ **社区增量滞后**
- 无 ⇒ 整个组从没采到 ⇒ **社区快照整体旧了一个版本**

用法:
  py -3 scripts/diag/coverage_gap_nature.py
"""
import json
import os
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(os.path.join(ROOT, '.diag', 'coverage_final.json'), encoding='utf-8') as f:
    cov = json.load(f)
B = set(cov['B_gap'])

with open(os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json'), encoding='utf-8') as f:
    skin = json.load(f)
with open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8') as f:
    l2d = json.load(f)

ids = set()
for k, v in l2d.items():
    if isinstance(v, dict) and v.get('id') is not None:
        ids.add(v.get('id'))
    else:
        try:
            ids.add(int(k))
        except (TypeError, ValueError):
            pass

need = {}
for v in skin.values():
    if not isinstance(v, dict):
        continue
    p = v.get('painting') or ''
    if p not in B:
        continue
    x = v.get('ship_l2d_id')
    vals = []
    if isinstance(x, list):
        vals = [i for i in x if isinstance(i, int)]
    elif isinstance(x, int):
        vals = [x]
    if vals:
        need[p] = vals

# ship_l2d_id 的编码：前面是 skin_id，末两位是序号
# 例：30409101 ~ 30409165 ⇒ skin=304091，序号 01..65
print('=' * 88)
print(f'22 个缺口的性质分析')
print('=' * 88)
print(f'{"模型":<24}{"需要行数":>9}{"skin 组":>10}{"该组已有":>10}  性质')

n_new, n_old = 0, 0
rows = []
for p in sorted(need):
    r = sorted(need[p])
    skin_group = r[0] // 100          # 去掉末两位序号
    same = [i for i in ids if i // 100 == skin_group]
    kind = '增量滞后（新皮肤）' if same else '该组完全没采'
    if same:
        n_new += 1
    else:
        n_old += 1
    rows.append((p, len(r), skin_group, len(same), kind))
    print(f'{p:<24}{len(r):>9}{skin_group:>10}{len(same):>10}  {kind}')

print(f'\n汇总: 增量滞后 {n_new} / 整组缺失 {n_old}')

# 看已有表的 id 最大值，判断快照版本新旧
print(f'\n已有 ship_l2d 表 id 范围: {min(ids)} ~ {max(ids)}')
gaps = [sorted(need[p])[0] for p in need]
print(f'缺口 id 范围:            {min(gaps)} ~ {max(gaps)}')

# 已有表的 id 分布（按 skin 组）
groups = collections.Counter(i // 100 for i in ids)
print(f'已有表覆盖的 skin 组数: {len(groups)}')
gap_groups = collections.Counter(sorted(need[p])[0] // 100 for p in need)
print(f'缺口涉及的 skin 组数:   {len(gap_groups)}')
overlap = set(groups) & set(gap_groups)
print(f'两类重叠组:             {len(overlap)} {sorted(overlap)[:5]}')
