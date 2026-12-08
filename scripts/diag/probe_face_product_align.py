"""验证：`render(face_override=n)` 的画布里，脸部位置是否与主图相同。

## 假设
`face_px` 是**主图**画布坐标。贴片按 `canvas.crop(face_px)` 从
`render(face_override=n)` 的画布裁 ⇒ **前提是两次 render 的画布坐标系一致**。

若不一致（例如表情那张脸的位置/尺寸不同），贴片就会整体偏移，
表现为「贴上去有细微偏差」。

## 判据（直接量产物）
1. 读 `face_slots.json` 的 `slot_px`
2. 取主图 `X.png` 和贴片 `X_faceN.png`
3. 在**主图**的 slot_px 区域 vs **贴片**整体，做归一化互相关
4. 若最佳偏移 != (0,0) ⇒ 两张图的脸不在同一相对位置 ⇒ 证实假设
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
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))


def gray(a):
    return a[:, :, :3].mean(axis=2) if a.shape[2] >= 3 else a[:, :, 0]


def best_shift(base_region, patch, max_shift=12):
    """在 base_region 内搜索 patch 的最佳位置。返回 (dx, dy, corr)。"""
    bg = gray(base_region).astype(np.float32)
    pg = gray(patch).astype(np.float32)
    h, w = pg.shape
    H, W = bg.shape
    if h > H or w > W:
        return None
    best = (0, 0, -2.0)
    for dy in range(0, min(max_shift, H - h) + 1):
        for dx in range(0, min(max_shift, W - w) + 1):
            sub = bg[dy:dy + h, dx:dx + w]
            a = sub - sub.mean()
            b = pg - pg.mean()
            den = np.sqrt((a ** 2).sum() * (b ** 2).sum())
            if den < 1e-6:
                continue
            c = float((a * b).sum() / den)
            if c > best[2]:
                best = (dx, dy, c)
    return best


CASES = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3', '2b_2']
for ck in CASES:
    bp = os.path.join(PV, ck + '.png')
    pp = os.path.join(PV, ck + '_face1.png')
    if not (os.path.isfile(bp) and os.path.isfile(pp)):
        print(f'{ck}: 缺文件')
        continue
    sl = slots.get(ck) or {}
    px = sl.get('slot_px')
    if not px:
        print(f'{ck}: 无 slot_px')
        continue
    x, y, w, h = px
    B = np.asarray(Image.open(bp).convert('RGBA'))
    P = np.asarray(Image.open(pp).convert('RGBA'))
    H, W = B.shape[:2]
    # 取主图上「slot 往外扩 24px」的区域作为搜索范围
    pad = 24
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(W, x + w + pad), min(H, y + h + pad)
    region = B[y0:y1, x0:x1]
    # 贴片等比缩放到 w×h
    Pi = Image.fromarray(P).resize((w, h), Image.LANCZOS)
    Pa = np.asarray(Pi)
    res = best_shift(region, Pa, max_shift=min(2 * pad, 24))
    print(f'\n=== {ck}  slot_px=[{x},{y},{w},{h}]  主图 {W}x{H} ===')
    if not res:
        print('  搜索失败')
        continue
    dx, dy, corr = res
    # region 起点是 (x0,y0)，贴片应该落在 (x-x0, y-y0)
    exp_dx, exp_dy = x - x0, y - y0
    real_dx, real_dy = dx, dy
    off_x, off_y = real_dx - exp_dx, real_dy - exp_dy
    print(f'  期望落点 (在 region 内): ({exp_dx}, {exp_dy})')
    print(f'  实测最佳落点          : ({real_dx}, {real_dy})  corr={corr:.4f}')
    print(f'  ⇒ 产物偏移: dx={off_x:+d} dy={off_y:+d}')
    if abs(off_x) <= 1 and abs(off_y) <= 1:
        print('     ✅ 产物层面是对齐的（偏移 ≤1px）')
    else:
        print(f'     ❌ 产物层面就偏了 {max(abs(off_x), abs(off_y))}px')