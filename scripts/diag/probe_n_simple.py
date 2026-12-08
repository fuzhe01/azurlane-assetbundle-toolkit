"""最简单的判据：把 X 与 X_n 直接缩放到同一画布，看是否重合。

## 看图事实（yixian_2 并排）
人物、屏风、桌子、地板完全一致，X_n 只是裁掉了画框外留白。
⇒ 如果两者是同一构图（只是画布尺寸不同），**直接缩放 normalized** 后应几乎重合。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')


def norm(p, size=300):
    im = Image.open(p).convert('RGBA')
    bg = Image.new('RGB', im.size, (255, 255, 255))   # 透明→白底
    bg.paste(im, (0, 0), im)
    return np.asarray(bg.resize((size, size), Image.LANCZOS)).astype(np.float32)


print(f'{"base":22s} {"直接缩放差的均方根":>18s} {"判定"}')
print('-' * 60)
for b in ('yixian_2', 'ougen_8', 'feiteliekaer_3', 'adaerbote_2',
          'adaerbote_3', 'a2', 'a2_2', '2b_2'):
    pa = os.path.join(PV, b + '.png')
    pb = os.path.join(PV, b + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        continue
    A, B = norm(pa), norm(pb)
    # 直接缩放到同尺寸后的差
    d = np.abs(A - B).mean()
    print(f'{b:22s} {d:18.2f} {"✅ 几乎重合" if d < 15 else "❌ 有偏移"}')

print()
print('=== 若直接缩放不重合，试「按内容 bbox 裁剪后再缩放」===')
print(f'{"base":22s} {"裁剪缩放差":>12s} {"X bbox":>18s} {"Xn bbox":>18s}')
print('-' * 80)


def content_bbox(p):
    im = Image.open(p).convert('RGBA')
    a = np.asarray(im.resize((400, 400), Image.LANCZOS))[:, :, 3]
    m = a >= 128
    if not m.any():
        return None
    ys, xs = np.where(m)
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


for b in ('yixian_2', 'ougen_8', 'feiteliekaer_3', 'adaerbote_2'):
    pa = os.path.join(PV, b + '.png')
    pb = os.path.join(PV, b + '_n.png')
    ba, bb = content_bbox(pa), content_bbox(pb)
    if not ba or not bb:
        continue
    ia = Image.open(pa).convert('RGBA').crop(tuple(int(v * Image.open(pa).size[i % 2] / 400) for i, v in enumerate(ba)))
    ib = Image.open(pb).convert('RGBA').crop(tuple(int(v * Image.open(pb).size[i % 2] / 400) for i, v in enumerate(bb)))
    bg1 = Image.new('RGB', ia.size, (255, 255, 255)); bg1.paste(ia, (0, 0), ia)
    bg2 = Image.new('RGB', ib.size, (255, 255, 255)); bg2.paste(ib, (0, 0), ib)
    A = np.asarray(bg1.resize((300, 300), Image.LANCZOS)).astype(np.float32)
    B = np.asarray(bg2.resize((300, 300), Image.LANCZOS)).astype(np.float32)
    d = np.abs(A - B).mean()
    print(f'{b:22s} {d:12.2f} {str(ba):>18s} {str(bb):>18s}')