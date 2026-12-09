"""X / X_n 对齐：**用裁剪关系**而不是模板匹配。

## 本轮的决定性证据（看图）
`yixian_2` 左右并排：人物、屏风、桌子、地板**完全一致**，
只是 `_n`（右）把**画框外的留白**裁掉了 ⇒ **两者是同一张画**。

⇒ 我此前所有判据失效的根因：
**我把 `_n` 的透明区误当成「抠掉背景」，实际上它是「画框外的透明留白」。**
原图的 alpha 常常 100% 不透明（背景是画出来的实心内容），
所以「_n 透明 ⇒ 原图那儿是背景」这个前提根本不成立。

## 正确的关系
```
X_n = X.crop(bbox_X ∩ bbox_Xn 的公共部分)   —— 两张图画的是同一幅画，只是画布大小不同
```
更准确地说：两张图是**同一幅画在不同尺寸的画布**上呈现，
人物在画布中的**相对位置**可能不同（因为画布比例不同）。

## 判据
把 `_n` 缩放到与 `X` 相同的**人物区**尺寸后，
在 `X` 上搜索最佳平移 ⇒ 残差应接近 0。
关键：**只在人物区（不透明区）比**，且用**结构相似性**（梯度相关）而非灰度
（两张图的抗锯齿/色彩处理不同，灰度差会有常数偏移）。

## 用结构相关（SSIM 简化版：梯度相关）
```
grad = Sobel 梯度
corr(grad_X_region, grad_Xn_scaled) > 0.9 ⇒ 同一张画
```
"""
import io
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
MEAS = 320


def load(p, meas=MEAS):
    im = Image.open(p).convert('RGBA')
    w, h = im.size
    s = meas / max(w, h)
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a, im.size


def grad_mag(g):
    """Sobel 梯度幅值（归一化）。"""
    gy, gx = np.gradient(g)
    m = np.sqrt(gx ** 2 + gy ** 2)
    return m / (m.max() + 1e-6)


def bbox(a):
    m = a[:, :, 3] >= 128
    if not m.any():
        return None
    ys, xs = np.where(m)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def align_one(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A, asz = load(pa)
    B, bsz = load(pb)
    ba, bb = bbox(A), bbox(B)
    if not ba or not bb:
        return None
    # 人物区尺寸比（先按 bbox 宽高比估 scale）
    wa, ha = ba[2] - ba[0], ba[3] - ba[1]
    wb, hb = bb[2] - bb[0], bb[3] - bb[1]
    if wa < 8 or ha < 8 or wb < 8 or hb < 8:
        return None

    # 尺度候选：让 _n 的人物区高度匹配 X 的人物区高度
    sc0 = ha / hb
    # 也试宽度匹配
    sc1 = wa / wb
    scales = sorted({round(sc0, 3), round(sc1, 3),
                     round((sc0 + sc1) / 2, 3),
                     round(sc0 * 0.95, 3), round(sc0 * 1.05, 3)})

    GA = grad_mag(A[:, :, :3].mean(axis=2) / 255.0)
    best = (-2, None)
    for sc in scales:
        wT, hT = int(round(B.shape[1] * sc)), int(round(B.shape[0] * sc))
        if wT < 20 or hT < 20 or wT > A.shape[1] or hT > A.shape[0]:
            continue
        Bi = np.asarray(Image.fromarray(B.clip(0, 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32)
        GB = grad_mag(Bi[:, :, :3].mean(axis=2) / 255.0)
        Mo = Bi[:, :, 3] >= 128
        if Mo.sum() < 300:
            continue
        # 在 A 的 bbox 内搜最佳平移（用不透明掩码区）
        ax0, ay0, ax1, ay1 = ba
        for dy in range(ay0, max(ay0 + 1, ay1 - hT + 1), 2):
            for dx in range(ax0, max(ax0 + 1, ax1 - wT + 1), 2):
                sub = GA[dy:dy + hT, dx:dx + wT]
                if sub.shape != GB.shape:
                    continue
                m = Mo
                a1 = sub[m]
                a2 = GB[m]
                if a1.std() < 1e-6 or a2.std() < 1e-6:
                    continue
                c = float(np.corrcoef(a1, a2)[0, 1])
                if c > best[0]:
                    best = (c, (sc, dx, dy, wT, hT))
    if best[1] is None:
        return None
    c, (sc, dx, dy, wT, hT) = best
    inv = asz[0] / A.shape[1]
    return {
        'base': base,
        'corr': round(c, 4),
        'scale': round(sc, 5),
        # 模板在 A 上的左上角 → 原图坐标
        'dx': int(round(dx * inv)),
        'dy': int(round(dy * inv)),
        # 贴到 X 原图坐标系时，模板左上角位置（就是 dx/dy），
        # 模板尺寸在原图坐标 = (wT,hT) * inv
        'w': int(round(wT * inv)),
        'h': int(round(hT * inv)),
        'x_size': list(asz),
        'n_size': list(bsz),
        'same': bool(c > 0.75),
    }


if __name__ == '__main__':
    comp = json.load(io.open(os.path.join(ROOT, '.diag', 'n_composition.json'),
                             encoding='utf-8'))
    bases = [c['base'] for c in comp]
    sample = '--sample' in sys.argv
    if sample:
        bases = bases[:12]
    print(f'处理 {len(bases)} 对')
    res = {}
    t0 = time.time()
    for i, b in enumerate(bases):
        r = align_one(b)
        if r:
            res[b] = r
        if (i + 1) % 25 == 0:
            print(f'  {i + 1}/{len(bases)}  {time.time() - t0:.0f}s', flush=True)
    ok = sum(1 for v in res.values() if v['same'])
    print()
    print(f'处理 {len(res)}，判定同一张画（grad corr>0.75）: {ok} '
          f'({ok / max(1, len(res)) * 100:.1f}%)')
    print()
    print(f'{"base":22s} {"corr":>7s} {"scale":>7s} {"dx":>7s} {"dy":>7s} {"w×h":>12s}')
    print('-' * 74)
    for k, v in list(res.items())[:15]:
        print(f'{k:22s} {v["corr"]:7.4f} {v["scale"]:7.3f} {v["dx"]:7d} {v["dy"]:7d} '
              f'{str(v["w"]) + "x" + str(v["h"]):>12s}')
    p = os.path.join(ROOT, '.diag', 'n_align_final.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print(f'\n[WRITE] {p}')