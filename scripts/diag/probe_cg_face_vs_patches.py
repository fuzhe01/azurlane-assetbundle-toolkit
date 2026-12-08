"""CG 里的脸 = 立绘的哪个表情？决定「贴片是否该叠到 CG 上」。

## 为什么必须查清
若 CG 显示的是**固定表情**（Spine setup pose），而贴片是立绘的**表情差分**，
那么：
· 把贴片叠到 CG 上 ⇒ 变成「CG 的姿势 + 立绘差分的脸」，可能语义不对
· 但**位置**仍必须对（否则就是你截图里那条竖带）

⇒ 本脚本量：CG 脸与立绘各表情贴片的相关度，看哪个最接近。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
CG = os.path.join(ROOT, 'Output', 'CG_v2')

d = json.load(io.open(os.path.join(ROOT, '.diag', 'cg_slots.json'), encoding='utf-8'))
if not d:
    print('cg_slots.json 还没有内容')
    raise SystemExit

pat = re.compile(r'^(.+)_face(\d+)\.png$')
faces = {}
for f in os.listdir(PV):
    m = pat.match(f)
    if m:
        faces.setdefault(m.group(1), []).append((int(m.group(2)), f))
for k in faces:
    faces[k].sort()

for k, v in list(d.items()):
    cg_p = os.path.join(CG, k + '.png')
    if not os.path.isfile(cg_p):
        continue
    x, y, w, h = v['x'], v['y'], v['w'], v['h']
    try:
        cg = np.asarray(Image.open(cg_p).convert('RGB'), dtype=np.float32)
    except Exception:
        continue
    if y + h > cg.shape[0] or x + w > cg.shape[1] or w < 8 or h < 8:
        print(f'  {k}: 槽位越界')
        continue
    face = cg[y:y + h, x:x + w]
    lst = faces.get(k)
    if not lst:
        print(f'  {k}: 无贴片')
        continue
    print(f'\n{k}  CG脸 {w}x{h}  ({len(lst)} 张贴片)')
    rows = []
    for num, f in lst[:8]:
        p = np.asarray(Image.open(os.path.join(PV, f)).convert('RGB')
                       .resize((w, h), Image.BILINEAR), dtype=np.float32)
        a = face.reshape(-1)
        b = p.reshape(-1)
        if a.std() < 1e-6 or b.std() < 1e-6:
            continue
        cc = float(np.corrcoef(a, b)[0, 1])
        rows.append((f, cc))
    for f, cc in rows:
        mark = '  ← 最接近' if cc == max(r[1] for r in rows) else ''
        print(f'    {f:28s} corr={cc:+.4f}{mark}')