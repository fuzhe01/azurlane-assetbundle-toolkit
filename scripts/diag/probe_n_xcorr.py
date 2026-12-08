"""用互相关搜索最佳对齐，判断 `_n` 与原图是否「同一构图的抽背景版」。

## 为什么之前的判据不可靠
上一版把 `_n` **居中**缩放到原图画布 ⇒ 若两者构图有偏移，相关系数会崩，
但那不代表"不是同一张图"。必须**搜索**最佳平移/缩放。

## 方法
1. 缩放到中等分辨率（~400px 长边）加速
2. 对 `_n` 在 [0.7, 1.4] 的尺度范围内，按 0.05 步长扫
3. 每个尺度下用 FFT 互相关找最佳平移
4. 取全搜索里的最大相关系数
判据：max_corr > 0.85 ⇒ 同一构图（抽背景）；否则不是。
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')


def prep(path, max_side=400):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = max_side / max(w, h)
    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    rgb = a[:, :, :3].mean(axis=2)
    alpha = a[:, :, 3] / 255.0
    rgb = rgb * alpha                     # 透明区归零，避免黑底干扰
    return rgb, alpha


def best_align(base, scales=None):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A, aA = prep(pa)
    B0, aB0 = prep(pb)
    if A.size < 64 or B0.size < 64:
        return None
    hA, wA = A.shape

    if scales is None:
        scales = [round(0.70 + 0.05 * i, 2) for i in range(15)]   # 0.70..1.40

    best = (None, -2, None, None)
    for sc in scales:
        nh, nw = int(B0.shape[0] * sc), int(B0.shape[1] * sc)
        if nh < 8 or nw < 8 or nh > hA * 3 or nw > wA * 3:
            continue
        B = np.asarray(Image.fromarray(B0).resize((nw, nh), Image.BILINEAR))
        aB = np.asarray(Image.fromarray((aB0 * 255).astype(np.uint8)).resize(
            (nw, nh), Image.BILINEAR)).astype(np.float32) / 255.0
        # 用「两者都不透明」的掩码做归一化互相关
        # 简化：把 B 补零到 A 的尺寸（中心贴），用 FFT 求所有平移的相似度
        # 这里用灰度 + 零均值归一化
        Ap = A - A.mean()
        Bp = B - B.mean() if B.std() > 1e-6 else B
        # FFT 相关（只做 padding 到 A 尺寸的两倍避免环绕）
        H = hA + nh
        W = wA + nw
        FA = np.fft.rfft2(Ap, s=(H, W))
        FB = np.fft.rfft2(Bp[::-1, ::-1], s=(H, W))
        cc = np.fft.irfft2(FA * FB, s=(H, W))
        # 归一化因子
        denom = (np.sqrt((Ap ** 2).sum()) * np.sqrt((Bp ** 2).sum()))
        if denom < 1e-6:
            continue
        val = cc.max() / denom
        if val > best[1]:
            idx = np.unravel_index(np.argmax(cc), cc.shape)
            best = (sc, float(val), (int(idx[1]), int(idx[0])), (nw, nh))
    if best[0] is None:
        return None
    return {
        'base': base,
        'scale': best[0],
        'corr': round(best[1], 4),
        'shift': best[2],
        'n_scaled': best[3],
        'same_composition': best[1] > 0.85,
    }


cases = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3', 'qibolin_3',
         'mengbiliai_4', 'xingdengbao_2', 'saiwasituoboer_2', 'afuleer_4']
print(f'{"base":22s} {"最佳scale":>9s} {"corr":>7s} {"判定"}')
print('-' * 70)
n_same = 0
for b in cases:
    r = best_align(b)
    if not r:
        print(f'{b:22s} 缺文件或被跳过')
        continue
    tag = '✅ 同一构图（抽背景）' if r['same_composition'] else '❌ 不同构图'
    if r['same_composition']:
        n_same += 1
    print(f'{b:22s} {r["scale"]:9.2f} {r["corr"]:7.4f} {tag}')
print()
print(f'同一构图: {n_same} / {len(cases)}')