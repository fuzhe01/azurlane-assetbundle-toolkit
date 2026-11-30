#!/usr/bin/env python3
"""把 .diag/l2dui_icons 下的 13 张图标拼成一张审查图（带名字标签）。"""
import os

from PIL import Image, ImageDraw

SRC = r'D:\azurlane-assetbundle-toolkit\.diag\l2dui_icons'
OUT = os.path.join(SRC, 'sheet.png')

files = sorted(f for f in os.listdir(SRC) if f.endswith('.png') and f != 'sheet.png')
CELL = 120
COLS = 5
rows = (len(files) + COLS - 1) // COLS
sheet = Image.new('RGBA', (COLS * CELL, rows * (CELL + 20)), (30, 30, 36, 255))
draw = ImageDraw.Draw(sheet)

for i, f in enumerate(files):
    im = Image.open(os.path.join(SRC, f)).convert('RGBA')
    # 等比缩放到 CELL 内
    im.thumbnail((CELL - 10, CELL - 10), Image.LANCZOS)
    cx = (i % COLS) * CELL
    cy = (i // COLS) * (CELL + 20)
    # 居中粘贴
    sheet.paste(im, (cx + (CELL - im.width) // 2, cy + (CELL - im.height) // 2), im)
    draw.text((cx + 4, cy + CELL + 2), f.replace('.png', ''), fill=(200, 200, 210, 255))

sheet.save(OUT)
print(OUT, sheet.size, os.path.getsize(OUT) // 1024, 'KB')
