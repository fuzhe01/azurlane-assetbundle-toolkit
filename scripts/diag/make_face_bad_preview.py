"""生成 13 个异常槽位的预览图：主图 + 贴片 + 贴片实际覆盖位置。

## 输出
一张拼图：每个皮肤一行，三列
  ① 主图缩略
  ② 贴片缩略
  ③ 主图 + 贴片按 slot_pct 叠上去（红框标出贴片范围）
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
OUT = os.path.join(ROOT, '.diag', 'face_bad_preview.png')

slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
MAX = 55.0
bad = []
for k, rec in slots.items():
    if not isinstance(rec, dict):
        continue
    p = rec.get('slot_pct')
    if not (isinstance(p, list) and len(p) == 4):
        continue
    w, h = float(p[2]), float(p[3])
    if w > MAX or h > MAX:
        bad.append((k, rec, w, h))
bad.sort(key=lambda x: -(x[2] * x[3]))

CELL_W, CELL_H = 260, 260
LABEL_H = 22
ROWS = len(bad)
COLS = 3
sheet = Image.new('RGB', (CELL_W * COLS, (CELL_H + LABEL_H) * ROWS + 30), (28, 30, 36))
dr = ImageDraw.Draw(sheet)
dr.text((8, 8), 'BAD FACE SLOTS: main | patch | overlay(red=slot)', fill=(230, 230, 230))

for i, (key, rec, w, h) in enumerate(bad):
    y = 30 + i * (CELL_H + LABEL_H)
    main_p = os.path.join(PV, key + '.png')
    face_p = os.path.join(PV, key + '_face1.png')
    mi = Image.open(main_p).convert('RGB') if os.path.isfile(main_p) else None
    fi = Image.open(face_p).convert('RGBA') if os.path.isfile(face_p) else None
    if mi is None:
        continue
    # ① 主图
    t1 = mi.copy()
    t1.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
    sheet.paste(t1, (0, y + LABEL_H))
    # ② 贴片
    if fi is not None:
        t2 = fi.copy()
        t2.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
        bg = Image.new('RGB', t2.size, (60, 60, 60))
        if t2.mode == 'RGBA':
            bg.paste(t2, (0, 0), t2)
        else:
            bg.paste(t2, (0, 0))
        sheet.paste(bg, (CELL_W, y + LABEL_H))
    # ③ 叠加（画红框）
    t3 = mi.copy()
    W, H = t3.size
    pct = rec['slot_pct']
    x0 = int(W * pct[0] / 100)
    y0 = int(H * pct[1] / 100)
    bw = int(W * pct[2] / 100)
    bh = int(H * pct[3] / 100)
    if fi is not None:
        fr = fi.resize((max(1, bw), max(1, bh)), Image.LANCZOS)
        if fr.mode == 'RGBA':
            t3.paste(fr, (x0, y0), fr)
    d3 = ImageDraw.Draw(t3)
    d3.rectangle([x0, y0, x0 + bw, y0 + bh], outline=(255, 40, 40), width=max(3, W // 300))
    t3.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
    sheet.paste(t3, (CELL_W * 2, y + LABEL_H))
    # 标签
    lab = f'{key}  slot={pct[2]:.1f}%x{pct[3]:.1f}%  px={bw}x{bh}'
    dr.text((4, y + 4), lab[:70], fill=(255, 200, 120))

sheet.save(OUT)
print(f'已生成: {OUT}  ({os.path.getsize(OUT) // 1024} KB, {sheet.size[0]}x{sheet.size[1]})')
print()
print('清单:')
for key, rec, w, h in bad:
    print(f'  {key:22s} slot={w:5.1f}% x {h:5.1f}%')
