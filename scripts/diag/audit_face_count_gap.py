"""查清 Paintingface(13910) 与 Paintings_v2/*_faceN(14276) 的 366 张差距来源。

两个可能来源：
A. compose_paintings_v2.py 的 face 包解析有两条路：
   `_face_bundle = _face_part["spr_bundle"] if _face_part else "paintingface/" + bundle_name`
   ⇒ 有的皮肤的 face 部件在**自己的 painting bundle** 里（parts 里 name=='face'），
     不走 paintingface bundle ⇒ extract_paintingface.py 根本没提取过它
B. paintingface bundle 里 Sprite 名字不是纯数字（extract 只存数字名？ compose 也只认数字）
"""
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PF = os.path.join(ROOT, 'Output', 'Paintingface')
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')

# Paintingface: <bundle>_<name>.png，name 可能是数字也可能含其他
pf = defaultdict(set)
pf_odd = []
for f in os.listdir(PF):
    if not f.endswith('.png'):
        continue
    stem = f[:-4]
    m = re.match(r'^(.+)_(\d+)$', stem)
    if m:
        pf[m.group(1).lower()].add(m.group(2))
    else:
        pf_odd.append(f)

# Paintings_v2
pv = defaultdict(set)
for f in os.listdir(PV):
    m = re.match(r'^(.+?)_face(\d+)\.png$', f)
    if m:
        pv[m.group(1).lower()].add(m.group(2))

print(f'Paintingface: {sum(len(v) for v in pf.values())} 张 / {len(pf)} bundle')
print(f'  非「_数字」命名的文件: {len(pf_odd)}')
for f in pf_odd[:6]:
    print(f'    {f}')
print(f'Paintings_v2: {sum(len(v) for v in pv.values())} 张 / {len(pv)} 皮肤')
print()

only_pv = set(pv) - set(pf)
only_pf = set(pf) - set(pv)
print(f'只在 Paintings_v2 有贴片的皮肤: {len(only_pv)}')
print(f'只在 Paintingface 有的 bundle : {len(only_pf)}')
print()

# 差异张数归因
n_only_pv = sum(len(pv[k]) for k in only_pv)
print(f'「只有 Paintings_v2」贡献张数: {n_only_pv}')
common = set(pv) & set(pf)
n_more_pv = 0
n_more_pf = 0
for k in common:
    if len(pv[k]) > len(pf[k]):
        n_more_pv += len(pv[k]) - len(pf[k])
    elif len(pf[k]) > len(pv[k]):
        n_more_pf += len(pf[k]) - len(pv[k])
print(f'共同皮肤里 Paintings_v2 更多的张数: {n_more_pv}')
print(f'共同皮肤里 Paintingface 更多的张数: {n_more_pf}')
print(f'净差: {n_only_pv + n_more_pv - n_more_pf}')
print()

print('=== 只在 Paintings_v2 有的皮肤（前 15）===')
for k in sorted(only_pv)[:15]:
    n = len(pv[k])
    # 判断它的 paintingface bundle 是否存在
    print(f'  {k:26s} {n} 张贴片')
print()
print('=== 只在 Paintingface 有的 bundle（前 10）===')
for k in sorted(only_pf)[:10]:
    print(f'  {k:26s} {len(pf[k])} 张')
