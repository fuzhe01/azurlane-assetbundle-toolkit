#!/usr/bin/env python3
"""修正：`ShoseOff` 的驱动件**跨越左右**（左 5 / 右 9），但要看**哪些真的变可见**。

## 为什么上一步结论错了
上一步按「默认 keyform 的 x 中心是否 <0」分左右，把 14 件分成了左 5 / 右 9。
但那 14 件里**大部分是物理/呼吸连带件**（如 `ArtMesh20` x∈[-3.61, 180.43] 跨整个宽度），
分「左/右」本身没有意义。

## 正确判据
只统计**在 ShoseOff 两态间 opacity 真的变化**的件，并按**这些件的可见范围**看覆盖哪只脚。
⇒ 必须查 `art_mesh_keyform.opacities`（moc3 的 keyform opacity 数据）。

## 本脚本
读 moc3 的 art_mesh keyform opacity，找出 **opacity 在 ShoseOff 档间变化的件**，
并给出它们的 x 范围。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
import moc3

p = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')
m = moc3.Moc3.from_file(p)

ame = list(m.get('art_mesh.ids'))
NA = len(ame)
kf_begin = list(m.get('art_mesh.keyform_begin_indices'))
kf_cnt = list(m.get('art_mesh.keyform_counts'))
k_begin = list(m.get('art_mesh_keyform.keyform_position_begin_indices'))
opac = list(m.get('art_mesh_keyform.opacities'))
kpos_begin = list(m.get('art_mesh_keyform.keyform_position_begin_indices'))
posxy = list(m.get('keyform_position.xys'))

print('=' * 92)
print('ougen_8：每个 art mesh 的 keyform opacity 分布')
print('=' * 92)
print(f'  art_mesh {NA}   keyform total {len(opac)}')

# 找出 opacity 在 keyform 之间**不一致**的件（= 会被某个参数切换显隐）
var = []
for i in range(NA):
    b0 = kf_begin[i] if i < len(kf_begin) else 0
    c = kf_cnt[i] if i < len(kf_cnt) else 0
    if c <= 1:
        continue
    ops = opac[b0:b0 + c]
    if not ops:
        continue
    mn, mx = min(ops), max(ops)
    if mx - mn > 0.01:
        var.append((i, mn, mx, c))

print(f'\n  opacity 在 keyform 间有变化的件: **{len(var)}** 个')
print(f'  {"idx":<6}{"name":<14}{"opMin":<8}{"opMax":<8}{"kf":<5}')

def xrange_of(i):
    try:
        b0 = kpos_begin[kf_begin[i]]
        xs = [posxy[b0 + k * 2] for k in range(4)]
        return min(xs), max(xs)
    except Exception:
        return None, None

for i, mn, mx, c in var[:40]:
    x0, x1 = xrange_of(i)
    xr = f'x=[{x0:.1f},{x1:.1f}]' if x0 is not None else ''
    print(f'  {i:<6}{str(ame[i]):<14}{mn:<8.3f}{mx:<8.3f}{c:<5}{xr}')

print('\n' + '=' * 92)
print('【说明】')
print('=' * 92)
print('''  这些件才是「会被某个参数切换显隐」的候选。
  下一步要把「哪个参数」对应到这些件 —— 用 `art_mesh.keyform_binding_band_indices`
  配合 `keyform_binding_index.indices` 的真语义（上一版猜错了）。

  ⚠️ 这解释了为什么 `ShoseOff` 的驱动件跨左右：那 14 件是**参数影响的所有件**，
     而其中真正**切换显隐**的只有少数。用户报的「双脚」要看这几个少数件覆盖哪些位置。
''')
