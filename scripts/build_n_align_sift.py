"""用 SIFT 特征点匹配求 X 与 X_n 的精确变换（单应/仿射）。

## 为什么这次会成功（前面全失败的原因）
- X 有背景、X_n 背景透明 ⇒ 整图比/alpha 比都被背景干扰
- 但**人物**（脸、衣服、伞、桌子）在两图里是**同一幅画** ⇒ 局部特征点完全一致
- SIFT 对缩放/平移/背景变化都鲁棒 ⇒ 直接从特征点求 homography

## 判据
- 匹配点数量 > 20
- RANSAC inlier 比例 > 0.5
- 求出的 homography 应是「缩放+平移」（无旋转/透视）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
import cv2
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')


def load_gray(p, max_side=1400):
    im = Image.open(p).convert('RGBA')
    w, h = im.size
    s = min(1.0, max_side / max(w, h))
    if s < 1.0:
        im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
    # 白底合成（透明区填白）
    bg = Image.new('RGB', im.size, (255, 255, 255))
    bg.paste(im, (0, 0), im)
    return np.asarray(bg.convert('L')), im.size, s


def align(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    A, asz, sa = load_gray(pa)
    B, bsz, sb = load_gray(pb)
    sift = cv2.SIFT_create(nfeatures=3000)
    kpA, desA = sift.detectAndCompute(A, None)
    kpB, desB = sift.detectAndCompute(B, None)
    if desA is None or desB is None or len(kpA) < 10 or len(kpB) < 10:
        return None
    flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=80))
    matches = flann.knnMatch(desA, desB, k=2)
    good = [m for m, n in matches if m.distance < 0.72 * n.distance]
    if len(good) < 8:
        return {'base': base, 'good': len(good), 'ok': False}
    src = np.float32([kpA[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kpB[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    # 求 X → X_n 的变换
    M, mask = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
                                          ransacReprojThreshold=3.0)
    if M is None:
        return {'base': base, 'good': len(good), 'ok': False}
    inliers = int(mask.sum()) if mask is not None else 0
    ratio = inliers / len(good)
    # M = [scale*cos -scale*sin tx; scale*sin scale*cos ty]
    sx = M[0, 0]; sy = M[1, 1]
    scale = (abs(sx) + abs(sy)) / 2
    angle = np.degrees(np.arctan2(M[1, 0], M[0, 0]))
    tx, ty = M[0, 2], M[1, 2]
    # 换算回原图坐标：网格→原图要除以各自的 s
    # X_n 网格坐标 = X 网格坐标 * scale + t
    # X_n 原图 = X_n 网格 / sb；X 原图 = X 网格 / sa
    # ⇒ X_n 原图 = (X 原图 * sa) * scale / sb + t / sb
    scale_orig = scale * sa / sb
    tx_orig = tx / sb
    ty_orig = ty / sb
    return {
        'base': base,
        'ok': bool(ratio > 0.5 and 0.3 < scale_orig < 3.0),
        'good': len(good),
        'inliers': inliers,
        'inlierRatio': round(float(ratio), 3),
        'scaleXn2X': round(float(scale_orig), 5),
        'angle': round(float(angle), 2),
        'tx': round(float(tx_orig), 2),
        'ty': round(float(ty_orig), 2),
        'xA': list(asz), 'nA': list(bsz),
        # 页面用法：把 X_n 显示时缩放 scaleXn2X 的倒数，再平移
    }


if __name__ == '__main__':
    cases = sys.argv[1:] or ['yixian_2', 'ougen_8', 'feiteliekaer_3',
                             'adaerbote_2', 'adaerbote_3', 'a2', 'a2_2', '2b_2']
    print(f'{"base":22s} {"good":>6s} {"inlier":>7s} {"scale":>8s} '
          f'{"angle":>7s} {"tx":>8s} {"ty":>8s}  判定')
    print('-' * 82)
    out = {}
    for b in cases:
        r = align(b)
        if not r:
            print(f'{b:22s} 无特征点')
            continue
        out[b] = r
        print(f'{r["base"]:22s} {r.get("good", 0):6d} {r.get("inliers", 0):7d} '
              f'{r.get("scaleXn2X", 0):8.4f} {r.get("angle", 0):7.1f} '
              f'{r.get("tx", 0):8.1f} {r.get("ty", 0):8.1f}  '
              f'{"✅" if r.get("ok") else "❌"}')
    ok = sum(1 for v in out.values() if v.get('ok'))
    print(f'\n成功 {ok}/{len(out)}')
    p = os.path.join(ROOT, '.diag', 'n_align_sift.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f'[WRITE] {p}')