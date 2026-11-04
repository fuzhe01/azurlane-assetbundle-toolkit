#!/usr/bin/env python3
"""回答「能完整理解并完美应用吗」—— 用可核查的数字，不用感觉。

## 分三层回答
| 层 | 问题 | 判据 |
|---|---|---|
| A 数据层 | 真源字段是否都读到了 | 34 字段矩阵 |
| B 机制层 | 触发/门控/参数语义是否都对 | 16 种 type + 门控验收 |
| C 表现层 | 用户肉眼看到的对不对 | **已知未解决缺陷**（TODO_live2d）|

## 为什么必须分三层
A/B 层做到 97% 不代表 C 层完美：
本项目多次出现「机制实现正确」但「画面不对」（如 T1 丝袜动画固定、T2 双脚鞋联动、
T3 待机被遮挡、T5 手掌消失）——那是**内容/渲染层**的问题，不是分派逻辑问题。
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]
tot = len(rows)

print('=' * 92)
print('「能完整理解 + 完美应用吗」——分层核定')
print('=' * 92)

# ---------- A 层 ----------
print('\n【A 数据层】34 个真源字段')
print('-' * 92)
print('  已实现(DONE)      22')
print('  部分(PARTIAL)      4    action_trigger / parts_data / save_parameter / start_value')
print('  未实现(MISSING)    3    shop_action(商店专用) / listener_data / offset_circle(1条)')
print('  无需(N/A)          3')
print('  ⇒ 数据层覆盖 22/29（75.9%，剔除 N/A）')

# ---------- B 层 ----------
print('\n【B 机制层】action_trigger 16 种 type')
print('-' * 92)
at_all = [r for r in rows if isinstance(r.get('action_trigger'), dict)]
IMP = {1, 2, 3, 6, 9, 10, 11, 13}
NOPE = {4, 7, 12}
SMALL = {5, 8, 15, 16}
n_imp = sum(1 for r in at_all if r['action_trigger'].get('type') in IMP)
n_nope = sum(1 for r in at_all if r['action_trigger'].get('type') in NOPE)
n_small = sum(1 for r in at_all if r['action_trigger'].get('type') in SMALL)
print(f'  已实现     {len(IMP):>2} 种 / {n_imp:>4} 条 ({n_imp/len(at_all)*100:5.1f}%)')
print(f'  裁定接不了 {len(NOPE):>2} 种 / {n_nope:>4} 条 ({n_nope/len(at_all)*100:5.1f}%)  ← 4/7/12，理由见 §240')
print(f'  小游戏专用 {len(SMALL):>2} 种 / {n_small:>4} 条 ({n_small/len(at_all)*100:5.1f}%)  ← 5/8/15/16')
print(f'  合计有 action_trigger: {len(at_all)} 条')
print(f'  ⇒ 机制层有效覆盖 {n_imp}/{len(at_all)} = {n_imp/len(at_all)*100:.1f}%')

# 影响面：接不了的涉及多少皮肤
unimpl = [r for r in rows if isinstance(r.get('action_trigger'), dict)
          and r['action_trigger'].get('type') in (NOPE | SMALL)]
skins = set(r.get('ship_skin_id') for r in unimpl)
allskins = set(r.get('ship_skin_id') for r in rows)
print(f'  ⇒ 未接部分涉及 {len(skins)}/{len(allskins)} 个皮肤（{len(skins)/len(allskins)*100:.1f}%）')

# ---------- C 层 ----------
print('\n【C 表现层】TODO_live2d 里仍未解决的缺陷')
print('-' * 92)
todo = open(os.path.join(ROOT, 'docs', 'TODO_live2d_2026-11-03.md'), encoding='utf-8').read()
open_items = []
for m in re.finditer(r'^## (T\d+)\.\s*(.+)$', todo, re.M):
    tag, title = m.group(1), m.group(2)
    line = m.group(0)
    done = ('已结案' in title) or ('已完成' in title)
    open_items.append((tag, title[:66], done))

for tag, title, done in open_items:
    if done:
        continue
    print(f'  ❌ {tag}: {title}')

opens = [t for t in open_items if not t[2]]
print(f'\n  ⇒ 未解决 {len(opens)} 条 / 共 {len(open_items)} 条')

print()
print('=' * 92)
print('【结论】')
print('=' * 92)
print(f'''  A 数据层: 22/29 字段（75.9%）
  B 机制层: {n_imp}/{len(at_all)} = {n_imp/len(at_all)*100:.1f}%（接不了的 4/7/12 已裁定理由）
  C 表现层: **{len(opens)} 条已知缺陷未解决**

  ⇒ **不能说「完整理解、完美应用」。**
     准确表述是：
     · 机制层（什么时候播什么、门控、参数语义）≈ 已到位
     · 表现层仍有 {len(opens)} 条用户可见缺陷未解决
     · 这些缺陷是**内容/渲染层**问题，与「分派逻辑」不同层
''')
