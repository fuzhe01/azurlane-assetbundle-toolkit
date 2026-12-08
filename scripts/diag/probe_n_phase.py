"""相位相关（FFT phase correlation）求 X→X_n 平移，纯 numpy 无依赖。

## 原理
两幅图若只差平移，其互功率谱的相位包含一个尖峰，反 FFT 后尖峰位置 = 平移量。
对缩放：先按候选 scale 缩放 X_n，再求平移，取峰值最大的。

## 关键：只用「人物特征区」
X 有背景、X_n 背景透明 ⇒ 整图比会被背景干扰。
⇒ 把两图都转成**梯度幅值**（背景渐变被抑制，人物边缘保留），再做相位相关。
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
MEAS = 512


def load(p):
    im = Image.open(p).convert('RGBA')
    w, h = im.size
    s = MEAS / max(w, h)
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    # 白底
    alpha = a[:, :, 3:4] / 255.0
    rgb = a[:, :, :3] * alpha + 255.0 * (1 - alpha)
    g = rgb.mean(axis=2) / 255.0
    # 梯度幅值（抑制平滑背景）
    gy, gx = np.gradient(g)
    gm = np.sqrt(gx ** 2 + gy ** 2)
    gm = (gm - gm.mean()) / (gm.std() + 1e-6)
    return gm, (w, h), s


def phase_corr(A, B):
    """返回 B 相对 A 的平移 (dx, dy) 与峰值。"""
    if A.shape != B.shape:
        A = A[:B.shape[0], :B.shape[1]]
    # 二维 Hann 窗：第一维对应行(h)，第二维对应列(w)
    W = np.hanning(A.shape[0])[:, None]     # 行方向
    H = np.hanning(A.shape[1])[None, :]     # 列方向
    win = W * H
    a = np.fft.fft2(A * win)
    b = np.fft.fft2(B * win)
    cross = a * np.conj(b)
    cross /= (np.abs(cross) + 1e-9)
    cc = np.fft.ifft2(cross).real
    idx = np.unravel_index(np.argmax(cc), cc.shape)
    peak = cc[idx]
    dy = idx[0] if idx[0] < A.shape[0] // 2 else idx[0] - A.shape[0]
    dx = idx[1] if idx[1] < A.shape[1] // 2 else idx[1] - A.shape[1]
    return dx, dy, float(peak)


def align(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A, asz, sa = load(pa)
    B0, bsz, sb = load(pb)
    # 把 B 先缩放到与 A 网格同尺寸范围
    best = None
    for sc in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6):
        wT = int(round(B0.shape[1] * sc))
        hT = int(round(B0.shape[0] * sc))
        if wT < 40 or hT < 40:
            continue
        B = np.asarray(Image.fromarray(B0).resize((wT, hT), Image.BILINEAR))
        # 放到 A 大小的画布中央
        canvas = np.zeros_like(A)
        x0 = (A.shape[1] - wT) // 2
        y0 = (A.shape[0] - hT) // 2
        if x0 < 0 or y0 < 0:
            continue
        # 相位相关：B canvas 相对 A 的平移
        dx, dy, peak = phase_corr(canvas, A)
        if best is None or peak > best[0]:
            best = (peak, sc, dx, dy)
    if not best:
        return None
    peak, sc, dx, dy = best
    return {
        'base': base,
        'peak': round(peak, 4),
        'scale': round(sc, 3),
        'dx': dx, 'dy': dy,
        'x_size': list(asz), 'n_size': list(bsz),
        'ok': bool(peak > 0.01),
    }


if __name__ == '__main__':
    cases = sys.argv[1:] or ['yixian_2', 'ougen_8', 'feiteliekaer_3',
                             'adaerbote_2', 'a2', 'a2_2', '2b_2']
    print(f'{"base":22s} {"peak":>8s} {"scale":>7s} {"dx":>6s} {"dy":>6s}  判定')
    print('-' * 62)
    out = {}
    for b in cases:
        r = align(b)
        if not r:
            print(f'{b:22s} 跳过')
            continue
        out[b] = r
        print(f'{r["base"]:22s} {r["peak"]:8.4f} {r["scale"]:7.3f} '
              f'{r["dx"]:6d} {r["dy"]:6d}  {"✅" if r["ok"] else "❌"}')
    p = os.path.join(ROOT, '.diag', 'n_align_phase.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f'[WRITE] {p}')