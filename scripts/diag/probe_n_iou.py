"""用「人物剪影形状」而非「像素颜色」判断 `_n` 是否同一构图。

## 为什么之前的互相关失败
`_n` 抽掉背景后，背景区变成透明（RGB 归零），
而原图的背景是有内容的 ⇒ 像素级相关必然低。
**但人物剪影（alpha 形状）应该高度一致**，若 `_n` 只是抽掉背景。

## 判据：alpha 掩码的 IoU（交并比）
把 `_n` 的 alpha 掩码按最佳 scale/shift 对齐到原图后，算：
```
IoU = |A∩B| / |A∪B|
```
· `_n` 是「原图抽背景」⇒ 人物剪影几乎完全重合 ⇒ IoU > 0.85
· `_n` 是「独立重绘」⇒ IoU 会明显低

⚠️ 关键：原图的 alpha 可能几乎全不透明（背景也是不透明的），
   此时 IoU 会对所有 scale/shift 都接近「B 的面积占比」⇒ 判据无效。
   ⇒ **必须先把原图的「背景区」估出来**：
     用 `_n` 的透明区作为「背景候选」，看原图那块区域的颜色是否**同质**
     （背景通常是大片渐变/纯色，方差低）。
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


def prep_alpha(path, max_side=420):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = max_side / max(w, h)
    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3], (a[:, :, 3] >= 128)


def iou_at(A_rgb, A_m, B_m, sc, shift):
    """把 B_m 按 scale/shift 贴到 A 网格，算 IoU。"""
    hA, wA = A_m.shape
    nh, nw = int(B_m.shape[0] * sc), int(B_m.shape[1] * sc)
    if nh < 8 or nw < 8:
        return None, None
    B = np.asarray(Image.fromarray((B_m * 255).astype(np.uint8)).resize(
        (nw, nh), Image.BILINEAR)) >= 128
    canvas = np.zeros((hA, wA), bool)
    ox, oy = shift
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(wA, ox + nw), min(hA, oy + nh)
    if x1 <= x0 or y1 <= y0:
        return None, None
    canvas[y0:y1, x0:x1] = B[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    inter = (A_m & canvas).sum()
    union = (A_m | canvas).sum()
    if union == 0:
        return None, None
    return inter / union, canvas


def analyze(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    Argb, Am = prep_alpha(pa)
    _, Bm = prep_alpha(pb)
    hA, wA = Am.shape
    best = (None, -1, None)

    for sc_i in range(12):
        sc = 0.70 + 0.05 * sc_i
        nh, nw = int(Bm.shape[0] * sc), int(Bm.shape[1] * sc)
        if nh < 8 or nw < 8:
            continue
        # 平移范围：覆盖整个画布
        for oy in range(-nh + 8, hA, max(4, hA // 24)):
            for ox in range(-nw + 8, wA, max(4, wA // 24)):
                v, canvas = iou_at(Argb, Am, Bm, sc, (ox, oy))
                if v is not None and v > best[1]:
                    best = (sc, v, (ox, oy))

    if best[1] < 0:
        return None
    sc, iou, shift = best

    # 关键补充：`_n` 的透明区（背景候选）在原图里是否「同质」
    _, canvas = iou_at(Argb, Am, Bm, sc, shift)
    bg_region = ~canvas
    if bg_region.sum() > 500:
        vals = Argb[bg_region]
        # 用「行/列方向的一阶差分均值」衡量同质度（背景平滑、人物区纹理多）
        bg_smooth = float(np.abs(np.diff(vals, axis=0)).mean()) if vals.shape[0] > 1 else 0
    else:
        bg_smooth = -1

    return {
        'base': base,
        'iou': round(float(iou), 4),
        'scale': round(sc, 2),
        'shift': list(shift),
        'bg_region_pct': round(float(bg_region.mean()) * 100, 2),
        'bg_smooth': round(bg_smooth, 2),
        'a_opaque_pct': round(float(Am.mean()) * 100, 2),
        'b_opaque_pct': round(float(Bm.mean()) * 100, 2),
    }


cases = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3', 'qibolin_3',
         'mengbiliai_4', 'xingdengbao_2', 'saiwasituoboer_2', 'afuleer_4']
print(f'{"base":22s} {"IoU":>7s} {"scale":>6s} {"_n不透明":>9s} {"被抽区%":>8s} {"同质度":>7s}')
print('-' * 76)
for b in cases:
    r = analyze(b)
    if not r:
        print(f'{b:22s} 跳过')
        continue
    print(f'{r["base"]:22s} {r["iou"]:7.4f} {r["scale"]:6.2f} '
          f'{r["b_opaque_pct"]:8.1f}% {r["bg_region_pct"]:7.1f}% {r["bg_smooth"]:7.2f}')