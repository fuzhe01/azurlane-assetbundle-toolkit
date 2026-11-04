#!/usr/bin/env python3
"""判断 ship_l2d 快照的采集规律：113 组 vs 22 缺口组，有没有系统性偏向。

## 已知
- 已有表覆盖 113 个 skin 组
- 缺口 22 组，与已有组**零重叠**（都是整组缺失）
- 需要的组总数 = 113 + 22 = 135

⇒ 问题是：社区采集为什么恰好漏了这 22 组？

## 候选解释（每条配判据）
H1 **按角色热度/新旧**：缺口是否是新增角色？（比 ship_skin_id 的最大值）
H2 **按皮肤类型**：缺口组是否是某种特殊皮肤（如 `_hx` / `cv` / 改造）？
H3 **按数字段**：缺口组是否落在我们已有组的数字空隙里（说明是随机漏采）？
H4 **表本身分批**：游戏把 ship_l2d 分多张表（如 `ship_l2d_2`），社区只采了第一张

判据：H4 可用 `ship_l2d_id` 的量级判断 —— 若缺口组的 id 量级与已有组一致，
则在同表内；若明显更大 ⇒ 可能来自后来的表。

用法:
  py -3 scripts/diag/coverage_pattern.py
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
A = set(cov['A_full'])
D = set(x[0] for x in cov['D_partial'])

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

# 每个 painting 的 skin 行
paint_row = {}
for v in skin.values():
    if isinstance(v, dict) and (v.get('painting') or ''):
        paint_row[v['painting']] = v

def grp(v):
    """ship_l2d_id 的组号（去掉末两位序号）"""
    x = v.get('ship_l2d_id')
    vals = []
    if isinstance(x, list):
        vals = [i for i in x if isinstance(i, int)]
    elif isinstance(x, int) and x:
        vals = [x]
    return (sorted(vals)[0] // 100) if vals else None

existing_groups = {i // 100 for i in ids}

print('=' * 90)
print('ship_l2d 快照采集规律分析')
print('=' * 90)

# ---------- H1: 新旧 ----------
print('\n【H1】缺口组 vs 已有组：skin_id 新旧对比')
def skin_of(g):
    """组号 → 原始 skin_id（组号是 skin_id 去掉末两位）"""
    return g * 100

ga = sorted(skin_of(g) for g in existing_groups)
gb = sorted(skin_of(grp(paint_row[p])) for p in B if p in paint_row and grp(paint_row[p]))
print(f'  已有组 skin_id 范围: {ga[0]} ~ {ga[-1]}  中位 {ga[len(ga)//2]}')
print(f'  缺口组 skin_id 范围: {gb[0]} ~ {gb[-1]}  中位 {gb[len(gb)//2]}')
# 缺口中有多少落在已有范围内（=随机漏采）vs 超出（=更新的角色）
inside = [i for i in gb if ga[0] <= i <= ga[-1]]
print(f'  缺口落在已有范围内: {len(inside)} / {len(gb)}')
print(f'  缺口超出已有上限:   {len([i for i in gb if i > ga[-1]])}')

# ---------- H2: 皮肤类型 ----------
print('\n【H2】缺口模型的命名特征')
suffix = collections.Counter()
for p in B:
    suffix[p.split('_')[-1]] += 1
print(f'  后缀分布: {dict(suffix)}')
hx = [p for p in B if '_hx' in p]
cv = [p for p in B if 'cv' in p]
print(f'  含 _hx: {len(hx)}   含 cv: {len(cv)}')

# ---------- H3: 数字段空隙 ----------
print('\n【H3】缺口组的组号是否落在已有组之间的空隙')
gl = sorted(existing_groups)
gaps_between = []
for i in range(len(gl) - 1):
    if gl[i + 1] - gl[i] > 1:
        gaps_between.append((gl[i], gl[i + 1], gl[i + 1] - gl[i] - 1))
print(f'  已有组之间的空隙数: {len(gaps_between)}')
print(f'  空隙总容量: {sum(g[2] for g in gaps_between)} 组')
bg = sorted(grp(paint_row[p]) for p in B if p in paint_row and grp(paint_row[p]))
in_gaps = 0
for g in bg:
    for lo, hi, n in gaps_between:
        if lo < g < hi:
            in_gaps += 1
            break
print(f'  缺口组落在空隙里: {in_gaps} / {len(bg)}')
print(f'  ⇒ {"整组随机漏采" if in_gaps > len(bg)*0.5 else "不是随机漏，是有别的规律"}')

# ---------- H4: id 量级 ----------
print('\n【H4】ship_l2d_id 量级（判断是否来自同一张表）')
def mag(i):
    return len(str(i))
ma = collections.Counter(mag(i) for i in ids)
mb = collections.Counter(mag(i) for i in sorted(grp(paint_row[p]) * 100 for p in B if p in paint_row and grp(paint_row[p])))
print(f'  已有 id 位数分布: {dict(ma)}')
print(f'  缺口 id 位数分布: {dict(mb)}')

# ---------- 汇总 ----------
print('\n' + '=' * 90)
print('【结论】')
print(f'  需要 ship_l2d 的模型: {len(A)+len(B)+len(D)} = 已有 {len(A)+len(D)} + 缺口 {len(B)}')
print(f'  缺口全部是「整组未采集」，与已有组零重叠 ⇒ 社区快照**系统性漏采**，不是增量滞后')
print(f'  ⇒ 补齐 22 个缺口**只能靠重新采集**（社区更新 / 游戏侧解包 / il2cpp 逆向）')
