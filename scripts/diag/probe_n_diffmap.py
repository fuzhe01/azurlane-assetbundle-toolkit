"""决定性判据：X 与 X_n 到底是「同一张图」还是「两张不同的画」。

## 用户坚持
> 「背景图绝对是可以对齐原图的，你再检查一遍，肯定是遗漏了什么。」

## 前面所有方法都失败的原因
- bbox：两者都是满幅图（bbox 贴边）⇒ 无信息
- alpha 剪影：原图背景实心 ⇒ 剪影=整张图 ⇒ 无信息
- 互相关：原图背景与 `_n` 透明区不同 ⇒ 天然低相关

## 本方法：直接做差分图
把 `_n` 按某个 scale 缩放、与 `X` 对齐后**逐像素差**：
- 若同一张图 ⇒ 人物区差 ≈ 0，只有背景区差大
- 若两张画     ⇒ **整个人物区都差**

判据：把差分图分成「`_n` 有像素区」与「`_n` 透明区」，分别算平均差。
```
同一张图 ⇒ 有像素区差 << 透明区差
两张画   ⇒ 有像素区差 ≈ 透明区差
```

## 再加一条：直接看脸的位置
两张图各自找「最像皮肤的暖色块」，比它的中心位置。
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
MEAS = 400


def load(p):
    im = Image.open(p).convert('RGBA')
    w, h = im.size
    s = MEAS / max(w, h)
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    return np.asarray(im).astype(np.float32), im.size


def skin_center(img):
    """找肤色块中心（暖色中高亮度）。返回 (cx, cy) 归一化坐标或 None。"""
    R, G, B = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    mx = np.maximum(np.maximum(R, G), B)
    mn = np.minimum(np.minimum(R, G), B)
    m = ((R > 95) & (G > 40) & (B > 20) & ((mx - mn) > 15)
         & (np.abs(R - G) > 15) & (R > G) & (R > B)
         & (img[:, :, 3] > 128))
    if m.sum() < 200:
        return None
    ys, xs = np.where(m)
    return (xs.mean() / img.shape[1], ys.mean() / img.shape[0], int(m.sum()))


def analyze(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A, asz = load(pa)
    B, bsz = load(pb)
    # 尺度：让 B 的高度匹配 A 的（按人物区而非整幅）
    sa = skin_center(A)
    sb = skin_center(B)
    if not sa or not sb:
        return None
    # 用肤色块数量比例估 scale（假设同源时像素总量相近）
    # 更稳：用两图**人物区**的高度比
    # 简化：扫几个 scale，找差分图里「有像素区」最小时的
    best = None
    for sc in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4):
        wT = int(round(B.shape[1] * sc))
        hT = int(round(B.shape[0] * sc))
        if wT < 20 or hT < 20 or wT > A.shape[1] or hT > A.shape[0]:
            continue
        Bi = np.asarray(Image.fromarray(B.clip(0, 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32)
        Aa = B[:, :, 3] >= 128
        # 直接把 Bi 放大到 A 的尺寸（contain：按高度对齐，居中）
        # ⇒ 若同源同尺度，人物应重合
        canvas = np.zeros_like(A)
        x0 = (A.shape[1] - wT) // 2
        y0 = (A.shape[0] - hT) // 2
        if x0 < 0 or y0 < 0:
            continue
        region = A[y0:y0 + hT, x0:x0 + wT]
        if region.shape[:2] != Bi.shape[:2]:
            continue
        opaque = Bi[:, :, 3] >= 128
        if opaque.sum() < 500:
            continue
        d = np.abs(region[:, :, :3] - Bi[:, :, :3]).mean(axis=2)
        d_opaque = float(d[opaque].mean())
        d_trans = float(d[~opaque].mean()) if (~opaque).sum() > 100 else float('nan')
        if best is None or d_opaque < best[1]:
            best = (sc, d_opaque, d_trans)
    if not best:
        return None
    sc, d_op, d_tr = best
    ratio = d_op / d_tr if d_tr == d_tr and d_tr > 0 else float('nan')
    return {
        'base': base, 'scale': sc,
        'd_opaque': round(d_op, 2), 'd_transparent': round(d_tr, 2) if d_tr == d_tr else None,
        'ratio': round(ratio, 4),
        'skin_a': (round(sa[0], 3), round(sa[1], 3)),
        'skin_b': (round(sb[0], 3), round(sb[1], 3)),
        'skin_shift': (round(abs(sa[0] - sb[0]), 3), round(abs(sa[1] - sb[1]), 3)),
    }


if __name__ == '__main__':
    src = json.load(io.open(os.path.join(ROOT, '.diag', 'n_samesource.json'),
                            encoding='utf-8'))
    picks = []
    for tier in ('A 同源', 'B 部分', 'C 不同'):
        ks = [k for k, v in src.items() if v['tier'] == tier][:4]
        picks += ks
    print(f'{"base":20s} {"tier":8s} {"scale":>6s} {"有像素区差":>10s} '
          f'{"透明区差":>9s} {"比值":>7s}  肤色中心位移')
    print('-' * 96)
    for k in picks:
        r = analyze(k)
        if not r:
            print(f'{k:20s} 跳过')
            continue
        t = src[k]['tier']
        print(f'{r["base"]:20s} {t:8s} {r["scale"]:6.2f} {r["d_opaque"]:10.2f} '
              f'{str(r["d_transparent"]):>9s} {str(r["ratio"]):>7s}  '
              f'{r["skin_shift"]}')