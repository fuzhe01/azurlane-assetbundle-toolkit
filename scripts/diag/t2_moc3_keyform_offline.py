#!/usr/bin/env python3
"""从 moc3 的 keyform 数据**离线**算出：`ShoseOff` 三档下有哪些部件可见、在左还是右。

## 为什么这条路最硬
真源里「某个参数取某值时哪些件显示」= **moc3 keyform 的 binding 数据**，
浏览器只是照它执行。⇒ **离线读 moc3 就能得到游戏里也会得到的答案**，
不必靠浏览器探针（也避开了 frozen 姿态 / loadParameters 复原 / 呼吸物理干扰）。

## moc3 数据结构（py-moc3 SECTION_LAYOUT）
```
parameter.ids                    参数名表
parameter.keyform_binding_begin_indices / counts   每个参数连接的 binding 条数
keyform_binding_index.indices    binding → 参数下标
keyform_binding_band.begin_indices / counts         binding 的“档带”范围
keyform_binding.keys_begin_indices / keys_counts    档带内的关键值
art_mesh.visibles                每个 art mesh 的**默认可见性位**
art_mesh.keyform_binding_band_indices  每个 art mesh 连到哪个档带（-1 = 不连）
art_mesh_keyform.opacities       每个 art mesh 在各 keyform 的 opacity
```

## 判据
对 `ShoseOff` 的每个档（-1 / 0 / 1），求「该档下 opacity > 0 的 art mesh 集合」，
并按 x 坐标分左右（左 = x<0，右 = x>0）。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')

import moc3

m = moc3.Moc3.from_file(P)

def g(k):
    try:
        return m.get(k)
    except Exception as e:
        return f'<ERR {e}>'

pids = list(g('parameter.ids'))
N = len(pids)
ame = list(g('art_mesh.ids'))
NA = len(ame)

print('=' * 92)
print(f'ougen_8  moc3 离线 keyform 分析')
print(f'  参数 {N}   art_mesh {NA}')
print('=' * 92)

# 参数 → 它的 binding 范围
p_bb = list(g('parameter.keyform_binding_begin_indices'))
p_bc = list(g('parameter.keyform_binding_counts'))

if 'ShoseOff' not in pids:
    sys.exit('✗ ShoseOff 不在参数表')
pi = pids.index('ShoseOff')
bb, bc = p_bb[pi], p_bc[pi]
print(f'\n  ShoseOff idx={pi}  binding 范围 [{bb}, {bb+bc})  条数={bc}')

# binding → (参数, 档带)
bi = list(g('keyform_binding_index.indices'))
band_begin = list(g('keyform_binding_band.begin_indices'))
band_counts = list(g('keyform_binding_band.counts'))
keys_begin = list(g('keyform_binding.keys_begin_indices'))
keys_counts = list(g('keyform_binding.keys_counts'))
keys = list(g('keyform_binding.keys_counts'))  # 下面单独读 key 值
try:
    keyvals = list(g('keyform_binding.keys')) if 'keyform_binding.keys' in str(m.get) else None
except Exception:
    keyvals = None

print(f'\n  binding 总数 {len(bi)}  band {len(band_begin)}  keys_counts {len(keys_counts)}')

# 找出 ShoseOff 连到哪些 band
bands = []
for b in range(bb, bb + bc):
    if b >= len(bi):
        continue
    if bi[b] != pi:
        continue
    bands.append(b)
print(f'\n  ShoseOff 的 binding 下标: {bands}')

# 每个 art mesh 连到哪个 band
a_band = list(g('art_mesh.keyform_binding_band_indices'))
am_vis = list(g('art_mesh.visibles'))
amtrl = list(g('art_mesh_keyform.opacities'))

target_bands = set()
for b in bands:
    if b < len(band_begin):
        target_bands.add(band_begin[b])

print(f'\n  相关 band 起点: {sorted(target_bands)}')

# 列出连到这些 band 的 art mesh
linked = []
for i in range(NA):
    if i >= len(a_band):
        break
    if a_band[i] in target_bands:
        linked.append(i)

print(f'\n【连到 ShoseOff 档带的 art mesh】 共 {len(linked)} 个')
print(f'  {"idx":<6}{"name":<14}{"visBits":<10}{"band":<8}')

# 顶点 x 范围（用于分左右）—— 用默认 keyform 的位置
kp_begin = list(g('art_mesh.keyform.begin_indices')) if False else None
try:
    kf_begin = list(g('art_mesh.keyform_begin_indices'))
    kf_cnt = list(g('art_mesh.keyform_counts'))
    kpos_begin = list(g('art_mesh_keyform.keyform_position_begin_indices'))
    posxy = list(g('keyform_position.xys'))
except Exception as e:
    print('  (位置段读失败:', e, ')')
    kf_begin = kf_cnt = kpos_begin = posxy = None

for i in linked[:30]:
    vb = am_vis[i] if i < len(am_vis) else '?'
    xr = ''
    if kf_begin is not None and i < len(kf_begin):
        b0 = kpos_begin[kf_begin[i]] if kf_begin[i] < len(kpos_begin) else None
        if b0 is not None:
            # 粗略取该 keyform 的前 2 个顶点 x
            xs = [posxy[b0 + k * 2] for k in range(0, min(8, max(1, (len(posxy) - b0) // 2)))]
            if xs:
                xr = f'x=[{min(xs):.1f},{max(xs):.1f}]'
    print(f'  {i:<6}{str(ame[i]):<14}{str(vb):<10}{str(a_band[i]) if i<len(a_band) else "?":<8}{xr}')

print('\n' + '=' * 92)
print('【说明】')
print('=' * 92)
print('''  `art_mesh.visibles` 是**默认可见性位**；实际 opacity 由 keyform 按参数值插值。
  ⇒ 要看「三档下各件 op」，需要按 keyform 权重插值（见下一版脚本）。
  本脚本先确认「哪些件**连到** ShoseOff 的档带」——这是联动范围的硬边界。''')
