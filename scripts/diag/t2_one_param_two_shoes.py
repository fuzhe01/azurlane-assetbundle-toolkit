#!/usr/bin/env python3
"""任务1：真源里 `TouchDrag17` → `ShoseOff` 一个参数，为何能控两只鞋？

## 关键（§256 已证）
不冻结、真实点击时，`ShoseOff` 切换**左右两侧都变**（净变化 47315 / 65754）。
⇒ 游戏里点一下确实控两只鞋。

## 但 `ship_l2d.json` 里 `TouchDrag17` 只映射 `ShoseOff` 一个参数
```
{"draw_able_name":"TouchDrag17","parameter":"ShoseOff","mode":1,"range":[0,1],
 "action_trigger":{"circle":true,"target":1,"type":2}}
```
⇒ 所以**两只鞋的联动必然发生在 moc3 数据内部**：`ShoseOff` 的 keyform
   同时改变了左脚件和右脚件的 opacity/顶点。

## 本脚本（离线，py-moc3）
用**正确的方法**读 moc3 的 keyform 数据：
  `art_mesh.keyform_binding_band_indices`  → 每个 art mesh 连到哪个「档带」
  `parameter.keyform_binding_begin/counts` → 每个参数连到哪些「binding」
  `keyform_binding_band.begin_indices`      → binding → 档带起点
  `art_mesh_keyform.opacities`              → 每个 art mesh 在各 keyform 的 opacity

判据：找出「opacity 随 ShoseOff 档位变化」的 art mesh，按**零件归属**分左右。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')

import moc3

m = moc3.Moc3.from_file(P)
g = m.get

pids = list(g('parameter.ids'))
ame = list(g('art_mesh.ids'))
NA, NP = len(ame), len(pids)

print('=' * 92)
print(f'ougen_8  参数 {NP}  art_mesh {NA}')
print('=' * 92)

# ── 段 1：参数 → binding 范围
p_bb = list(g('parameter.keyform_binding_begin_indices'))
p_bc = list(g('parameter.keyform_binding_counts'))
# ── 段 2：binding → 参数（真语义：keyform_binding_index 是「binding → 参数下标」）
bi = list(g('keyform_binding_index.indices'))
# ── 段 3：binding → 档带起点
band_begin = list(g('keyform_binding_band.begin_indices'))
band_counts = list(g('keyform_binding_band.counts'))

print(f'\n  binding 总数 {len(bi)}   档带 {len(band_begin)}')

if 'ShoseOff' not in pids:
    sys.exit('✗ 无 ShoseOff')
pi = pids.index('ShoseOff')
bb, bc = p_bb[pi], p_bc[pi]
print(f'  ShoseOff idx={pi}  binding 范围 [{bb},{bb + bc})  count={bc}')
print(f'    该范围 bi[] 值 = {bi[bb:bb + bc]}')

# 我的假设：bi[b] = 参数下标。验证：bi 的取值范围应是 0..NP-1
print(f'  bi 取值范围 [{min(bi)}, {max(bi)}]   NP-1={NP - 1}')
print(f'  ⇒ bi 是参数下标吗？ {"是" if max(bi) < NP else "**否**"}')

# 若 bi 是参数下标，找所有「连到 ShoseOff」的 binding
bands_of_shose = []
for b, pval in enumerate(bi):
    if pval == pi:
        bands_of_shose.append(b)
print(f'\n  全库中 bi==ShoseOff(idx={pi}) 的 binding: {len(bands_of_shose)} 个 → {bands_of_shose[:10]}')

# art mesh → band
a_band = list(g('art_mesh.keyform_binding_band_indices'))
print(f'  art_mesh.band_indices 取值范围 [{min(a_band)}, {max(a_band)}]')

target_bands = set()
for b in bands_of_shose:
    if b < len(band_begin):
        target_bands.add(band_begin[b])
print(f'  这些 binding 的档带起点: {sorted(target_bands)}')

# 哪些 art mesh 连到这些档带
linked = [i for i in range(NA) if i < len(a_band) and a_band[i] in target_bands]
print(f'\n【连到 ShoseOff 档带的 art mesh】 {len(linked)} 个')

# 读 opacity keyform
kf_begin = list(g('art_mesh.keyform_begin_indices'))
kf_cnt = list(g('art_mesh.keyform_counts'))
opac = list(g('art_mesh_keyform.opacities'))

print(f'\n  {"idx":<6}{"name":<14}{"opMin":<8}{"opMax":<8}{"kf":<5}')
for i in linked[:40]:
    b0, c = kf_begin[i], kf_cnt[i]
    ops = opac[b0:b0 + c] if c else []
    mn = min(ops) if ops else 0
    mx = max(ops) if ops else 0
    print(f'  {i:<6}{str(ame[i]):<14}{mn:<8.3f}{mx:<8.3f}{c:<5}')

print('\n' + '=' * 92)
print('【判读】')
print('=' * 92)
print('''  · 若 `bi` 是参数下标（max < NP）⇒ 上面的 linked 就是「被 ShoseOff 驱动的件」
  · 若 `bi` 不是（max >= NP）⇒ keyform_binding_index 是别的语义，需另查

  ⇒ 然后按这些件的**零件归属（part）**或**顶点位置**判断左右，
     就能回答「一个参数怎么控两只鞋」。''')
