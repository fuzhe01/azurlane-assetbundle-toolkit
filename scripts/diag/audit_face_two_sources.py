"""核实用户疑问 1：extract_paintingface.py 与 compose_paintings_v2.py 是否产出重复。

- `Output/Paintingface/<bundle>_<n>.png`  ← extract_paintingface.py（原始贴图，未裁切/未合成）
- `Output/Paintings_v2/<key>_faceN.png`   ← compose_paintings_v2.py（合成后裁到脸槽）

判据：同一皮肤的贴片像素内容是否相同、尺寸是否相同。
"""
import hashlib
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
PF = os.path.join(ROOT, 'Output', 'Paintingface')
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')

# Paintingface: <bundle>_<n>.png
pf = defaultdict(dict)
for f in os.listdir(PF):
    if not f.endswith('.png'):
        continue
    stem = f[:-4]
    m = re.match(r'^(.+)_(\d+)$', stem)
    if m:
        pf[m.group(1).lower()][m.group(2)] = os.path.join(PF, f)

# Paintings_v2: <key>_faceN.png
pv = defaultdict(dict)
for f in os.listdir(PV):
    m = re.match(r'^(.+?)_face(\d+)\.png$', f)
    if m:
        pv[m.group(1).lower()][m.group(2)] = os.path.join(PV, f)

print(f'Paintingface bundle: {len(pf)}   Paintings_v2 皮肤: {len(pv)}')
common = set(pf) & set(pv)
print(f'两边都有的皮肤: {len(common)}')
print()

def info(p):
    im = Image.open(p)
    im.load()
    return im.size, hashlib.md5(im.tobytes()).hexdigest()

same_content = diff_size = total_cmp = 0
samples = []
for k in sorted(common)[:400]:        # 抽样 400 个皮肤
    for n in sorted(set(pf[k]) & set(pv[k]), key=lambda x: int(x)):
        a, b = pf[k][n], pv[k][n]
        try:
            (sa, ha) = info(a)
            (sb, hb) = info(b)
        except Exception:
            continue
        total_cmp += 1
        if ha == hb:
            same_content += 1
        elif sa != sb:
            diff_size += 1
        if len(samples) < 6 and sa != sb:
            samples.append((k, n, sa, sb))

print(f'抽样比对 {total_cmp} 对')
print(f'  像素完全相同: {same_content}')
print(f'  尺寸不同（不同产物）: {diff_size}')
print()
print('尺寸差异样例（Paintingface vs Paintings_v2）:')
for k, n, sa, sb in samples:
    print(f'  {k:22s} #{n}: {sa}  vs  {sb}')
