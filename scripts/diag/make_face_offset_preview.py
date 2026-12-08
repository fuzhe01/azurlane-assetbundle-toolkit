"""生成 10 个「偏移>2px」皮肤的对比预览：当前位置 vs 补偿后位置。

## 用户要求先预览再决定
输出一张拼图，每个皮肤一行三列：
  ① 当前位置（slot_pct 原值）
  ② 补偿后位置（slot_pct + 亚像素偏移）
  ③ 差异可视化（红=原位置框，绿=补偿后框）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(ROOT, '.diag', 'face_offset_preview.png')

slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
sub = json.load(io.open(os.path.join(PV, 'face_slot_subpixel.json'), encoding='utf-8'))
submap = {r['key']: r for r in sub}

# 只取可信且偏移 >2px 的
targets = []
for r in sub:
    if r['ncc'] < 0.85:
        continue
    mag = (r['dx'] ** 2 + r['dy'] ** 2) ** 0.5
    if mag <= 2.0:
        continue
    targets.append((r, mag))
targets.sort(key=lambda x: -x[1])

CELL = 300
LABEL = 24
sheet = Image.new('RGB', (CELL * 2, (CELL + LABEL) * len(targets) + 30), (26, 28, 34))
dr = ImageDraw.Draw(sheet)
dr.text((8, 8), 'FACE OFFSET >2px :  LEFT=current   RIGHT=current+offset(red=old,green=new)',
        fill=(230, 230, 230))

for i, (r, mag) in enumerate(targets):
    key = r['key']
    mp = os.path.join(PV, key + '.png')
    fp = os.path.join(PV, key + '_face1.png')
    if not (os.path.isfile(mp) and os.path.isfile(fp)):
        continue
    mi = Image.open(mp).convert('RGB')
    fi = Image.open(fp).convert('RGBA')
    W, H = mi.size
    rec = slots.get(key) or {}
    p = rec.get('slot_pct')
    if not p:
        continue
    x0 = W * p[0] / 100
    y0 = H * p[1] / 100
    bw = W * p[2] / 100
    bh = H * p[3] / 100
    # ① 当前位置
    a = mi.copy()
    fr = fi.resize((max(1, int(bw)), max(1, int(bh))), Image.LANCZOS)
    a.paste(fr, (int(x0), int(y0)), fr)
    # ② 补偿后 + 双框
    b = mi.copy()
    nx0, ny0 = x0 + r['dx'], y0 + r['dy']
    b.paste(fr, (int(nx0), int(ny0)), fr)
    db = ImageDraw.Draw(b)
    lw = max(2, W // 400)
    db.rectangle([x0, y0, x0 + bw, y0 + bh], outline=(255, 50, 50), width=lw)
    db.rectangle([nx0, ny0, nx0 + bw, ny0 + bh], outline=(50, 255, 80), width=lw)
    # 缩放粘贴
    a.thumbnail((CELL, CELL), Image.LANCZOS)
    b.thumbnail((CELL, CELL), Image.LANCZOS)
    y = 30 + i * (CELL + LABEL)
    sheet.paste(a, (0, y + LABEL))
    sheet.paste(b, (CELL, y + LABEL))
    dr.text((4, y + 6), f'{key}  dx={r["dx"]:+.2f} dy={r["dy"]:+.2f} ({mag:.1f}px) ncc={r["ncc"]:.3f}',
            fill=(255, 210, 120))

sheet.save(OUT)
print(f'已生成: {OUT} ({os.path.getsize(OUT)//1024} KB, {sheet.size[0]}x{sheet.size[1]})')
print()
for r, mag in targets:
    print(f'  {r["key"]:22s} dx={r["dx"]:+6.2f} dy={r["dy"]:+6.2f} = {mag:5.1f}px  ncc={r["ncc"]:.3f}')