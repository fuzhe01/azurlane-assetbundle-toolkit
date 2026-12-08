"""验证 SIFT 变换：把 X_n 按 (scale,tx,ty) 贴回 X 画布，看人物是否重合。

## 变换语义（build_n_align_sift.py）
  X_n 原图坐标 = X 原图坐标 * scale + (tx, ty)
  scale≈1 ⇒ 纯平移

## 验证方法
  aligned_n(p) = X_n(p*scale + t)  —— 把 X_n 采样到 X 的坐标系
  在 X_n 的不透明区（人物）比较 aligned_n 与 X 的像素差
  ⇒ 若 SIFT 正确，人物区 RGB 差应该很小（<20）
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

d = json.load(io.open(os.path.join(ROOT, '.diag', 'n_align_sift.json'),
                      encoding='utf-8'))


def verify(base, out_preview=False):
    v = d.get(base)
    if not v:
        return None
    ia = Image.open(os.path.join(PV, base + '.png')).convert('RGBA')
    ib = Image.open(os.path.join(PV, base + '_n.png')).convert('RGBA')
    sc, tx, ty = v['scaleXn2X'], v['tx'], v['ty']
    W, H = ia.size
    A = np.asarray(ia).astype(np.float32)
    B = np.asarray(ib).astype(np.float32)
    # 对 X 画布每个像素 p，采样 X_n 在 p*sc + t
    hB, wB = B.shape[:2]
    # 先采样到 X 的画布尺寸
    Bs = np.asarray(ib.resize((W, H), Image.BILINEAR)).astype(np.float32)
    # 再平移 -t（因为 Xn(p)=X(p*sc+t) → 对齐图在 p 处取 Xn(p*sc+t)）
    M = np.float32([[sc, 0, tx], [0, sc, ty]])
    aligned = np.asarray(
        ib.transform((W, H), Image.Transform.AFFINE, data=tuple(M.ravel()),
                     resample=Image.BILINEAR, fillcolor=(0, 0, 0, 0))).astype(np.float32)
    # 人物区 = aligned 的不透明区
    m = aligned[:, :, 3] >= 200
    if m.sum() < 1000:
        return {'base': base, 'err': '人物区太小', 'npix': int(m.sum())}
    diff = np.abs(A[:, :, :3][m] - aligned[:, :, :3][m])
    # 排除边沿（羽化前硬裁边）取内部
    d_mean = float(diff.mean())
    d_med = float(np.median(diff))
    # 对照：不做变换直接比的差
    diff0 = np.abs(A[:, :, :3][m] - Bs[:, :, :3][m])
    d0_mean = float(diff0.mean())
    out = {
        'base': base,
        'scale': round(sc, 5), 'tx': round(tx, 1), 'ty': round(ty, 1),
        'person_pixels': int(m.sum()),
        'diff_after_mean': round(d_mean, 2),
        'diff_after_median': round(d_med, 2),
        'diff_before_mean': round(d0_mean, 2),
        'improved': bool(d_mean < d0_mean * 0.8),
    }
    if out_preview:
        # 生成半透明叠加预览（X 50% + aligned 50%）
        ov = Image.blend(ia.convert('RGB'), Image.fromarray(
            aligned.astype(np.uint8), 'RGBA').convert('RGB'), 0.5)
        ov.thumbnail((600, 600))
        p = os.path.join(ROOT, '.diag', 'align_' + base + '.jpg')
        ov.save(p, 'JPEG', quality=80)
        out['preview'] = p
    return out


if __name__ == '__main__':
    cases = sys.argv[1:] or ['yixian_2', 'ougen_8', 'feiteliekaer_3',
                             'adaerbote_2', 'a2']
    print(f'{"base":20s} {"scale":>8s} {"tx":>8s} {"ty":>8s} '
          f'{"变换前差":>10s} {"变换后差":>10s} {"判定"}')
    print('-' * 82)
    for i, b in enumerate(cases):
        r = verify(b, out_preview=(i < 2))
        if not r or 'err' in r:
            print(f'{b:20s} {r}')
            continue
        print(f'{r["base"]:20s} {r["scale"]:8.4f} {r["tx"]:8.1f} {r["ty"]:8.1f} '
              f'{r["diff_before_mean"]:10.2f} {r["diff_after_mean"]:10.2f}  '
              f'{"✅ 对齐有效" if r["improved"] else "❌ 未改善"}')
        if r.get('preview'):
            print(f'    预览: {r["preview"]}')