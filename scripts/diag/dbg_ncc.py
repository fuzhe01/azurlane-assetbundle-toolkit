"""调试 NCC：为什么相关系数只有 0.1？

## 怀疑
`ncc_map` 里 `np.fft.rfft2(A, s=(H,W))` 把 A 和 T 都 padding 到 (H,W)=（hA+hT, wA+wT），
但 A 的零频/能量都变了，且取 `valid[:hA-hT+1, ...]` 的偏移量算错。
正确的互相关 padding 应是 `H = hA + hT - 1`，且 valid 区从 `hT-1` 开始。

## 本脚本
用手工暴力搜索（numpy 切片）在小分辨率上验证：
若暴力搜索的 corr 也很低 ⇒ 说明两张图本来就不匹配（不是算法 bug）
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
    return a[:, :, :3].mean(axis=2), a[:, :, 3]


def brute_ncc(A, T, Tm, step=4):
    """暴力搜索：把 T（含 mask Tm）在 A 上滑动，算掩码内 NCC。"""
    hA, wA = A.shape
    hT, wT = T.shape
    if hT > hA or wT > wA:
        return None
    n = int(Tm.sum())
    if n < 100:
        return None
    TmSum = T[Tm.astype(bool)].sum()
    TmSq = (T ** 2)[Tm.astype(bool)].sum()
    Tg = np.where(Tm > 0, T, 0)
    best = (-2, 0, 0)
    for y in range(0, hA - hT + 1, step):
        for x in range(0, wA - wT + 1, step):
            sub = A[y:y + hT, x:x + wT]
            ssum = sub[Tm.astype(bool)].sum()
            ssq = (sub ** 2)[Tm.astype(bool)].sum()
            cross = (sub * Tg).sum()
            num = cross - ssum * TmSum / n
            den = np.sqrt(max(1e-9, ssq - ssum ** 2 / n)) * \
                  np.sqrt(max(1e-9, TmSq - TmSum ** 2 / n))
            c = num / den
            if c > best[0]:
                best = (float(c), x, y)
    return best


for base in ('ougen_8', 'feiteliekaer_3'):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        continue
    Ag, Aa = prep(pa, 200)
    Ng, Na = prep(pb, 200)
    print(f'\n=== {base}  A={Ag.shape}  N={Ng.shape} ===')
    print(f'  A 不透明 {float((Aa >= 128).mean()) * 100:.1f}%   '
          f'N 不透明 {float((Na >= 128).mean()) * 100:.1f}%')

    # 试几个 scale，暴力搜索
    for sc in (0.7, 0.85, 1.0, 1.15, 1.3):
        wT = int(round(Ng.shape[1] * sc))
        hT = int(round(Ng.shape[0] * sc))
        if wT < 20 or hT < 20 or wT >= Ag.shape[1] or hT >= Ag.shape[0]:
            continue
        Ti = np.asarray(Image.fromarray((Na * 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
        Ni = np.asarray(Image.fromarray(Ng).resize((wT, hT), Image.BILINEAR))
        Tm = (Ti >= 0.5).astype(np.float32)
        r = brute_ncc(Ag, Ni, Tm, step=4)
        if r:
            print(f'  scale={sc:.2f}  corr={r[0]:.4f}  at ({r[1]},{r[2]})  '
                  f'{"✅" if r[0] > 0.7 else ""}')

    # 反向：把 A 当模板去匹配 N（若 N 是 A 的子集，这也该有高相关）
    print('  --- 反向（A 缩到 N 尺寸当模板）---')
    for sc in (0.7, 0.85, 1.0):
        wT = int(round(Ag.shape[1] * sc))
        hT = int(round(Ag.shape[0] * sc))
        if wT < 20 or hT < 20:
            continue
        Ai = np.asarray(Image.fromarray(Ag).resize((wT, hT), Image.BILINEAR))
        Am = np.ones((hT, wT), np.float32)
        r = brute_ncc(Ng, Ai, Am, step=4)
        if r:
            print(f'  scale={sc:.2f}  corr={r[0]:.4f}')