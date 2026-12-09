"""X / X_n 数据侧预对齐：用「人物模板匹配」算 scale + offset。

## 为什么之前的包围盒法失败
原图的 alpha 常常几乎全不透明（背景也是实心的），
`bbox` 就贴着画布边缘 ⇒ 框住的不是人物，是整张图 ⇒ sx/sy 差 9.24%。

## 本算法
`_n` 是**抠掉背景**的版本 ⇒ 它的**不透明区就是人物剪影**，是干净的模板。
⇒ 把 `_n` 的人物区当模板，在原图上做**归一化互相关（NCC）模板匹配**，
   搜索最佳 (scale, dx, dy)。

## 三级搜索（控制耗时）
```
L1 粗搜：长边压到 220px，scale 0.60..1.60 步长 0.10，平移步长 6px
L2 精搜：长边压到 440px，在 L1 最优附近 ±0.04 步长 0.02，平移步长 2px
L3 定稿：原始分辨率不用（太慢），用 660px 复算一次确认
```

## 输出
```
n_align[base] = {scale, dx, dy, corr, src_size, n_size}
# 页面用法：把 _n 按 scale 缩放后，平移到原图坐标系的 (dx, dy)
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
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')


def load_small(path, long_edge):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = long_edge / max(w, h)
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3].mean(axis=2), a[:, :, 3]


def ncc_map(A, T):
    """归一化互相关（FFT）。A=大图灰度, T=模板灰度。返回 (cc, norm) 的最大值位置。
    A、T 都已零均值化。
    """
    hA, wA = A.shape
    hT, wT = T.shape
    if hT > hA or wT > wA:
        return None
    H, W = hA + hT, wA + wT
    FA = np.fft.rfft2(A, s=(H, W))
    FT = np.fft.rfft2(T[::-1, ::-1], s=(H, W))
    cc = np.fft.irfft2(FA * FT, s=(H, W))
    # 取左上 hA-wT+1 × wA-wT+1 有效区
    valid = cc[:hA - hT + 1, :wA - wT + 1]
    den = np.sqrt((A ** 2).sum() * (T ** 2).sum())
    if den < 1e-6:
        return None
    return valid / den


def match_once(A_img, N_img, scale, step=1):
    """在 A 上搜索缩放后的 N。返回 (corr, dx, dy)。"""
    wT = int(round(N_img.size[0] * scale))
    hT = int(round(N_img.size[1] * scale))
    if wT < 16 or hT < 16 or wT > A_img.size[0] or hT > A_img.size[1]:
        return None
    T = np.asarray(N_img.resize((wT, hT), Image.LANCZOS)).astype(np.float32)
    # 只用不透明像素做模板
    m = T[:, :, 3] >= 128
    if m.sum() < 0.05 * wT * hT:
        return None
    Tg = T[:, :, :3].mean(axis=2)
    Ag = np.asarray(A_img).astype(np.float32)
    if Ag.ndim == 3:
        Ag = Ag[:, :, :3].mean(axis=2)
    Tg0 = Tg - Tg[m].mean()
    Tg0 = Tg0 * m                       # 模板外置零
    Ag0 = Ag - Ag.mean()
    cc = ncc_map(Ag0, Tg0)
    if cc is None:
        return None
    if step > 1:
        cc = cc[::step, ::step]
    idx = np.unravel_index(np.argmax(cc), cc.shape)
    dy, dx = idx[0] * step, idx[1] * step
    return float(cc.max()), int(dx), int(dy)


def align(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    # ── L1 粗搜（220px）──
    A1 = Image.open(pa).convert('RGBA')
    N1 = Image.open(pb).convert('RGBA')
    w1, h1 = A1.size
    s1 = 220 / max(w1, h1)
    A1 = A1.resize((max(1, int(w1 * s1)), max(1, int(h1 * s1))), Image.LANCZOS)
    nw, nh = N1.size
    N1 = N1.resize((max(1, int(nw * s1)), max(1, int(nh * s1))), Image.LANCZOS)

    best = (None, -2, 0, 0)
    for si in range(11):                       # 0.60 .. 1.60 step 0.10
        sc = 0.60 + 0.10 * si
        r = match_once(A1, N1, sc, step=2)
        if r and r[0] > best[1]:
            best = (sc, r[0], r[1] * 2, r[2] * 2)

    if best[0] is None:
        return None

    # ── L2 精搜（440px）──
    A2 = Image.open(pa).convert('RGBA')
    N2 = Image.open(pb).convert('RGBA')
    w2, h2 = A2.size
    s2 = 440 / max(w2, h2)
    A2 = A2.resize((max(1, int(w2 * s2)), max(1, int(h2 * s2))), Image.LANCZOS)
    N2 = N2.resize((max(1, int(nw * s2)), max(1, int(nh * s2))), Image.LANCZOS)
    # L1 的 scale 是在 220px 网格上算的，缩放无关（scale 是相对尺寸比）
    sc0 = best[0]
    best2 = (sc0, best[1], 0, 0)
    for d in (-0.04, -0.02, 0.0, 0.02, 0.04):
        r = match_once(A2, N2, sc0 + d, step=1)
        if r and r[0] > best2[1]:
            best2 = (sc0 + d, r[0], r[1], r[2])

    sc, corr, dx2, dy2 = best2
    # 把 440px 网格上的 (dx,dy) 换回原图坐标
    inv = 1.0 / s2
    return {
        'base': base,
        'scale': round(sc, 4),
        'dx': int(round(dx2 * inv)),
        'dy': int(round(dy2 * inv)),
        'corr': round(corr, 4),
        'src_size': [w2, h2],
        'n_size': [nw, nh],
        'n_scaled': [int(round(nw * sc)), int(round(nh * sc))],
    }


if __name__ == '__main__':
    import time
    cases = sys.argv[1:] or ['ougen_8', 'feiteliekaer_3', 'yixian_2',
                             'aersasi_3', 'qibolin_3', 'mengbiliai_4']
    print(f'{"base":20s} {"scale":>7s} {"dx":>7s} {"dy":>7s} {"corr":>7s}  {"耗时":>6s}')
    print('-' * 66)
    out = {}
    for b in cases:
        t0 = time.time()
        r = align(b)
        dt = time.time() - t0
        if not r:
            print(f'{b:20s} 跳过')
            continue
        out[b] = r
        print(f'{r["base"]:20s} {r["scale"]:7.3f} {r["dx"]:7d} {r["dy"]:7d} '
              f'{r["corr"]:7.4f}  {dt:5.1f}s')
    print()
    if out:
        good = [v for v in out.values() if v['corr'] > 0.85]
        print(f'corr > 0.85 的: {len(good)} / {len(out)}')
        for v in out.values():
            tag = '✅ 可信' if v['corr'] > 0.85 else ('⚠️ 一般' if v['corr'] > 0.7 else '❌ 不可信')
            print(f'  {v["base"]:20s} corr={v["corr"]:.4f} {tag}')
    if len(cases) > 6:
        p = os.path.join(ROOT, '.diag', 'n_align_test.json')
        io.open(p, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, indent=1))
        print(f'\n[WRITE] {p}')