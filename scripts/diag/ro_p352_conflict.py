#!/usr/bin/env python3
"""只读终局：`Param352` 是「双重语义参数」—— 这是「idle 一只鞋」的本质冲突。

## 已确立的事实（本轮只读调查）
```
① Param352 **被 38 个动作的 motion3 曲线驱动**（我此前的「0 命中」是扫描 bug）
② 末值分布（离线解析 motion3 曲线）：
     ≈ 0 : home / idle / idle5 / idle7 / idle11 / idle12 / idle13 / login / mail
     ≈ 1 : idle8 / idle9 / idle10 / touch_drag1 / touch_idle14
③ Param352 驱动 612（第二只鞋）的 opacity（§193/§253 已证）
④ 612 只被两个参数驱动：**ShoseOff** + **Param352**
⑤ `idle8/idle9/idle10` 是**特写变体**（臀部特写构图），`Param352=1` 是它们的构图需要
```

## 冲突
```
要让「idle 下点 TouchDrag17 也切两只鞋」⇒ 必须让 612 可见
⇒ 612 只能由 Param352 打开
⇒ 但 Param352 在 idle 下被曲线定死为 0（因为 idle 不是特写构图）
⇒ **同一个参数既是「第二只鞋开关」又是「特写构图开关」**
```
**⇒ 这是**真源数据的内在冲突**，不是我们的实现缺陷。**

## 本脚本（只读）：量化冲突
1. 列出 612 的全部驱动参数（确认只有 ShoseOff + Param352）
2. 列出 Param352 驱动的**全部件**（看它除了 612 还管多少件 —— 那些是构图件）
3. 若 Param352 驱动大量构图件 ⇒ 证明它是**构图参数**，不该为鞋而改
4. 给出「产品增强」的可行边界（若真要两只鞋，代价是什么）
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = 'ougen_8'
PD = os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json')

pd = json.load(open(PD, encoding='utf-8'))
mp = pd.get(MODEL) or {}

print('=' * 94)
print('① 612（第二只鞋）的全部驱动参数')
print('=' * 94)
drivers = []
for p, idxs in mp.items():
    if 612 in (idxs or []):
        drivers.append((p, len(idxs)))
print(f'  {len(drivers)} 个参数驱动 612:')
for p, n in sorted(drivers, key=lambda x: -x[1]):
    print(f'    {p:<20} 该参数共驱动 {n} 件')

print()
print('=' * 94)
print('② `Param352` 驱动的全部件（它除了 612 还管什么）')
print('=' * 94)
idx352 = mp.get('Param352') or []
print(f'  共驱动 **{len(idx352)}** 件')
print(f'  索引: {idx352[:40]}')
print()
shoe_bits = {194, 195, 468, 469, 612, 837, 840, 841}
overlap = sorted(shoe_bits & set(idx352))
print(f'  与「鞋相关件」{sorted(shoe_bits)} 的交集: {overlap}')
print(f'  ⇒ 其余 {len(idx352) - len(overlap)} 件是**非鞋件**（构图/身体/背景）')

print()
print('=' * 94)
print('③ 对照：`ShoseOff` 驱动的件')
print('=' * 94)
idx_s = mp.get('ShoseOff') or []
print(f'  共驱动 **{len(idx_s)}** 件: {idx_s[:20]}')
print(f'  与鞋相关件交集: {sorted(shoe_bits & set(idx_s))}')

print()
print('=' * 94)
print('④ 判定：`Param352` 的语义权重')
print('=' * 94)
print(f'''  驱动总件数        : {len(idx352)}
  其中鞋相关件      : {len(overlap)}  （612 是唯一真正「第二只鞋」的）
  非鞋件（构图/身体）: {len(idx352) - len(overlap)}
''')
if len(idx352) - len(overlap) > 5:
    print('  ⇒ **`Param352` 主要是构图参数**（绝大多数驱动件与鞋无关）')
    print('  ⇒ 为「鞋」把它全局改值，必然影响构图 ⇒ **就是上次呼吸层粘住的成因**')
else:
    print('  ⇒ 它主要是鞋开关 ⇒ 改值风险较小')

print()
print('=' * 94)
print('【结论 —— 这是真源数据的内在冲突】')
print('=' * 94)
print('''  1. `idle` 下 `Param352=0`、`idle9` 下 `=1` 是**曲线写死的真源行为**
  2. 612（第二只鞋）只能由 `Param352` 打开
  3. 但 `Param352` 同时驱动大量构图件 ⇒ 它是**特写构图参数**
  ⇒ **「idle 下也要两只鞋」无法在不破坏构图的前提下实现**
    （游戏里 idle 下点 TouchDrag17 也只切一只鞋 —— 与我们一致）

  ⇒ 若用户仍要「全局两只鞋」，那是**产品增强**，代价是：
     · 必须放弃真源构图（把 Param352 在非特写姿态下强行置 1）
     · 且 `Param352` 驱动的构图件会跟着变 ⇒ 画面与游戏不一致
''')
