"""判定「X 与 X_n 是否同一张画」——用**多尺度 RGB 模板匹配 + 剪影形状双判据**。

## 前几轮的弯路（已排除的假设，务必记下）
```
① 包围盒对齐       ❌ 原图 alpha 常 100% 不透明 ⇒ bbox 贴边，没有语义
② alpha mask 匹配  ❌ 拿剪影去匹配实心背景的原图，无从谈起
③ 全尺度 NCC       ❌ 模板缩放越界，返回 -2 表示搜索失败
```

## 本轮正确做法
`_n` 的不透明区是**人物实际像素**。若它与原图同源，则：
- 在**原图 RGB** 上做遮罩 NCC，会给出 corr > 0.9 的尖峰
- 同时 `_n` 的剪影应落在原图该区域

## 双判据
```
corr > 0.85 且 拟合位置合理（模板落在画布内）
⇒ A 类：同源，可算 scale/offset 做丝滑切换
否则 ⇒ B 类：独立画作，只能用交叉淡入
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
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')


def prep(path, long_edge):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = long_edge / max(w, h)
    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3], a[:, :, 3]


def ncc(A, T, Tm):
    """A: 灰度大图; T: 灰度模板; Tm: 模板 mask。返回 (corr, dx, dy) 或 None。"""
    hA, wA = A.shape
    hT, wT = T.shape
    if hT > hA or wT > wA or hT < 12 or wT < 12:
        return None
    m = Tm > 0.5
    npx = int(m.sum())
    if npx < 200:
        return None
    Tsum, Tsq = T[m].sum(), (T ** 2)[m].sum()
    # 用 FFT 一次性算所有位置的 cross / ssum / ssq
    H, W = hA + hT, wA + wT
    FA = np.fft.rfft2(A, s=(H, W))
    FT = np.fft.rfft2(T[::-1, ::-1], s=(H, W))
    cross = np.fft.irfft2(FA * FT, s=(H, W))[:hA - hT + 1, :wA - wT + 1]
    # 掩码版 sum/ssq：用 mask 当核做卷积
    mk = np.fft.rfft2(Amask := (m.astype(np.float32))[::-1, ::-1], s=(H, W))
    ssum = np.fft.irfft2(FA * mk, s=(H, W))[:hA - hT + 1, :wA - wT + 1]
    A2 = A ** 2
    FA2 = np.fft.rfft2(A2, s=(H, W))
    ssq = np.fft.irfft2(FA2 * mk, s=(H, W))[:hA - hT + 1, :wA - wT + 1]
    num = cross - ssum * Tsum / npx
    vA = ssq - ssum ** 2 / npx
    vT = Tsq - Tsum ** 2 / npx
    den = np.sqrt(np.maximum(vA, 1e-9)) * np.sqrt(max(vT, 1e-9))
    cc = num / den
    cc = np.nan_to_num(cc, nan=-1.0, posinf=-1.0, neginf=-1.0)
    idx = np.unravel_index(np.argmax(cc), cc.shape)
    return float(cc[idx]), int(idx[1]), int(idx[0])


def test(base, meas=300):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A_rgb, A_a = prep(pa, meas)
    T_rgb, T_a = prep(pb, meas)
    Ag = A_rgb.mean(axis=2) / 255.0
    Tm = (T_a >= 128).astype(np.float32)
    if Tm.sum() < 300:
        return None
    out = {'base': base, 'best': None}
    for sc in (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.45, 1.6):
        wT = int(round(T_rgb.shape[1] * sc))
        hT = int(round(T_rgb.shape[0] * sc))
        if wT < 24 or hT < 24:
            continue
        Ti = np.asarray(Image.fromarray(T_rgb.clip(0, 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
        Mi = np.asarray(Image.fromarray((Tm * 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
        r = ncc(Ag, Ti.mean(axis=2), Mi)
        if r and (out['best'] is None or r[0] > out['best'][0]):
            out['best'] = (r[0], r[1], r[2], sc)
    if out['best'] is None:
        return None
    corr, dx, dy, sc = out['best']
    out.update({'corr': round(corr, 4), 'dx': dx, 'dy': dy, 'scale': sc,
                'same_source': bool(corr > 0.85)})
    return out


if __name__ == '__main__':
    comp = json.load(io.open(os.path.join(ROOT, '.diag', 'n_composition.json'),
                             encoding='utf-8'))
    bases = [c['base'] for c in comp]
    sample = sys.argv[1:] or bases[:10]
    print(f'{"base":22s} {"corr":>8s} {"dx":>5s} {"dy":>5s} {"scale":>6s}  判定')
    print('-' * 70)
    res = {}
    t0 = time.time()
    for b in sample:
        r = test(b)
        if not r:
            print(f'{b:22s} 跳过')
            continue
        res[b] = r
        tag = '✅ 同源' if r['same_source'] else '❌ 独立画作'
        print(f'{r["base"]:22s} {r["corr"]:8.4f} {r["dx"]:5d} {r["dy"]:5d} '
              f'{r["scale"]:6.2f}  {tag}')
    print(f'\n耗时 {time.time() - t0:.1f}s   同源 {sum(1 for v in res.values() if v["same_source"])}/{len(res)}')