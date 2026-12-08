"""关键修正：用 `_n` 的 **RGB 内容**（不是 alpha mask）去原图上做模板匹配。

## 为什么之前全错
我一直拿 `_n` 的 **alpha mask**（剪影形状）当模板去匹配原图的**灰度**。
但原图背景是实心不透明的 ⇒ 在原图上找"剪影形状"根本无从谈起。

**正确做法**：`_n` 的不透明区里是**人物的实际像素**。
若 `_n` 是原图抠出来的 ⇒ 那块像素在原图上**逐像素相同** ⇒
拿 `_n` 的 RGB 当模板、在原图 RGB 上做 NCC，应该给出 corr > 0.9 的尖峰。

## 判据
```
corr > 0.90 且 IoU(缩放后剪影 vs 匹配位置) > 0.85  ⇒  `_n` 确实是原图的一部分
corr < 0.50                                        ⇒  `_n` 是另一张画（独立排版）
```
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


def prep(path, long_edge):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = long_edge / max(w, h)
    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3], a[:, :, 3]


def ncc_rgb_match(Argbf, Am, Trgbf, Tm, sc_list, step=2):
    """用 Trgbf（模板 RGB）在 Argbf 上做遮罩 NCC，返回最佳 (corr, dx, dy, scale)。"""
    hA, wA = Am.shape
    best = (-2, 0, 0, 1.0)
    Trgb0, Tm0 = Trgbf, Tm
    for sc in sc_list:
        hT, wT = Tm0.shape
        wT2, hT2 = int(round(wT * sc)), int(round(hT * sc))
        if wT2 < 20 or hT2 < 20 or wT2 >= wA or hT2 >= hA:
            continue
        # 缩模板（RGB 与 mask 同一插值）
        Ti = np.asarray(Image.fromarray((Trgb0 * 255).clip(0, 255)
                                        .astype(np.uint8))
                        .resize((wT2, hT2), Image.BILINEAR)).astype(np.float32) / 255
        Mi = np.asarray(Image.fromarray((Tm0 * 255).astype(np.uint8))
                        .resize((wT2, hT2), Image.BILINEAR)).astype(np.float32) / 255
        m = Mi > 0.5
        npx = int(m.sum())
        if npx < 300:
            continue
        # 逐像素三通道一起算
        Tfg = Ti.mean(axis=2, keepdims=False)
        Tsum = Tfg[m].sum()
        Tsq = (Tfg ** 2)[m].sum()
        best_this = (-2, 0, 0)
        for y in range(0, hA - hT2 + 1, step):
            for x in range(0, wA - wT2 + 1, step):
                sub = Argbf[y:y + hT2, x:x + wT2].mean(axis=2)
                ssum = sub[m].sum()
                ssq = (sub ** 2)[m].sum()
                cross = (sub * Tfg)[m].sum()
                num = cross - ssum * Tsum / npx
                den = (np.sqrt(max(1e-9, ssq - ssum ** 2 / npx))
                       * np.sqrt(max(1e-9, Tsq - Tsum ** 2 / npx)))
                c = num / den
                if c > best_this[0]:
                    best_this = (float(c), x, y)
        if best_this[0] > best[0]:
            best = (best_this[0], best_this[1], best_this[2], sc)
    return best


CASES = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3', 'qibolin_3', '2b_2']
print(f'{"base":20s} {"最佳corr":>9s} {"dx":>6s} {"dy":>6s} {"scale":>6s}  判定')
print('-' * 72)
for base in CASES:
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        print(f'{base:20s} 缺文件')
        continue
    A_rgb, A_a = prep(pa, 340)
    T_rgb, T_a = prep(pb, 340)
    Am = A_a >= 128
    Tm = (T_a >= 128).astype(np.float32)
    if Tm.sum() < 500:
        print(f'{base:20s} 模板太小')
        continue
    r = ncc_rgb_match(A_rgb, Am, T_rgb, Tm,
                      [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4], step=2)
    corr, dx, dy, sc = r
    tag = '✅ 是原图的一部分' if corr > 0.90 else ('⚠️ 部分匹配' if corr > 0.5 else '❌ 另一张画')
    print(f'{base:20s} {corr:9.4f} {dx:6d} {dy:6d} {sc:6.2f}  {tag}')