"""换判据：`_n` 是不是原图「抽掉背景」的版本？

## 为什么放弃包围盒对齐
`ougen_8` 的原图 bbox 是 (0,0,2673,1540) —— **贴着画布边缘**，
说明它没有真正的透明背景，整个人物+背景铺满画布。
包围盒在这种图上没有语义 ⇒ sx/sy 差 9.24%，方案不成立。

## 新判据：直接比较像素
若 `_n` 是「原图抽掉背景」，那么：
① 把 `_n` 缩放到原图尺寸后，**两者人物区（都不透明）的颜色应高度相关**
② `_n` 的透明区 == 原图的**背景区**（原图不透明但 _n 透明的部分）
③ 原图本身若有透明区，应被 `_n` 的透明区完全覆盖

判据：缩放对齐后，重叠不透明区的 **均方差 < 12**（同图抽背景），
     或 **相关系数 > 0.9**。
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


def compare(base, max_side=900):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    ia = Image.open(pa).convert('RGBA')
    ib = Image.open(pb).convert('RGBA')
    # 统一缩放到原图尺寸（_n 铺到同样画布）
    w, h = ia.size
    s = min(1.0, max_side / max(w, h))
    if s < 1.0:
        ia = ia.resize((int(w * s), int(h * s)), Image.LANCZOS)
    tw, th = ia.size
    # _n 等比缩放到「宽度匹配」再看（保持比例，避免形变干扰判断）
    ratio_w = tw / ib.size[0]
    ratio_h = th / ib.size[1]
    ib2 = ib.resize((int(ib.size[0] * ratio_w), int(ib.size[1] * ratio_h)),
                    Image.LANCZOS)
    # 贴到同尺寸画布（居中）
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    ox = (tw - ib2.size[0]) // 2
    oy = (th - ib2.size[1]) // 2
    canvas.paste(ib2, (ox, oy))

    A = np.asarray(ia).astype(np.float32)
    B = np.asarray(canvas).astype(np.float32)
    ta = A[:, :, 3] >= 128
    tb = B[:, :, 3] >= 128
    both = ta & tb
    only_a = ta & ~tb          # 原图有、_n 没有 = 被抽掉的背景
    out = {
        'base': base,
        'orig': list(ia.size),
        'n': list(Image.open(pb).size),
        'ratio_w': round(ratio_w, 4),
        'ratio_h': round(ratio_h, 4),
        'opaque_a': round(float(ta.mean()), 4),
        'opaque_b': round(float(tb.mean()), 4),
        'both': int(both.sum()),
        'only_a_pct': round(float(only_a.mean()) * 100, 2),
    }
    if both.sum() > 1000:
        da = A[:, :, :3][both]
        db = B[:, :, :3][both]
        mse = float(np.mean((da - db) ** 2))
        # 相关系数（灰度）
        ga = da.mean(axis=1)
        gb = db.mean(axis=1)
        if ga.std() > 1e-6 and gb.std() > 1e-6:
            corr = float(np.corrcoef(ga, gb)[0, 1])
        else:
            corr = 0.0
        out['mse'] = round(mse, 2)
        out['rmse'] = round(mse ** 0.5, 2)
        out['corr'] = round(corr, 4)
        out['same_picture'] = bool(mse ** 0.5 < 12 or corr > 0.9)
    return out


for b in ('ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3', 'qibolin_3',
          'mengbiliai_4', 'xingdengbao_2'):
    r = compare(b)
    if not r:
        print(f'{b:20s} 缺文件')
        continue
    print(f'{b:20s} orig={r["orig"]}  n={r["n"]}  '
          f'ratio_w={r["ratio_w"]:.3f} ratio_h={r["ratio_h"]:.3f}')
    print(f'{"":20s} 不透明: 原图 {r["opaque_a"] * 100:5.1f}%  '
          f'_n {r["opaque_b"] * 100:5.1f}%  仅原图有 {r["only_a_pct"]:5.1f}%')
    if 'mse' in r:
        print(f'{"":20s} RMSE={r["rmse"]}  corr={r["corr"]}  '
              f'⇒ {"✅ 同一张图（抽掉背景）" if r["same_picture"] else "❌ 不是同一张图"}')
    print()