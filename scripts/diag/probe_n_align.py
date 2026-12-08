"""验证「按人物包围盒对齐」能否实现 X / _n 丝滑切换。

## 方案
`_n` 只比原图少了背景留白，人物中心偏移仅 0.2%/1.2%。
⇒ 把 `_n` 缩放并平移到「其人物包围盒 与 原图人物包围盒 重合」的位置。
   切换时页面只需把主图 `<img>` 换成 `_n` 且套上同样的 transform，人物不会跳。

## 本脚本在**数据侧**预计算每对的变换参数，避免前端运行时算：
```
n_align[base] = {scale, offsetX, offsetY}   # 把 _n 映射到原图坐标系
```
判据：把 `_n` 按此参数贴到原图坐标系后，两张的人物包围盒重合度 > 95%。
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


def bbox_alpha(arr):
    m = arr[:, :, 3] >= 128
    if not m.any():
        return None
    ys, xs = np.where(m)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def compute_pair(base):
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, base + '_n.png')
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        return None
    try:
        ia = Image.open(pa)
        ib = Image.open(pb)
    except Exception:
        return None
    wa, ha = ia.size
    wb, hb = ib.size
    A = np.asarray(ia.convert('RGBA'))
    B = np.asarray(ib.convert('RGBA'))
    ba = bbox_alpha(A)
    bb = bbox_alpha(B)
    if not ba or not bb:
        return None
    # 原图人物宽高
    bwA, bhA = ba[2] - ba[0], ba[3] - ba[1]
    bwB, bhB = bb[2] - bb[0], bb[3] - bb[1]
    if bwA <= 0 or bhA <= 0 or bwB <= 0 or bhB <= 0:
        return None
    # 缩放：让 _n 的人物框尺寸 == 原图的人物框尺寸（取两轴均值，保持不形变）
    sx = bwA / bwB
    sy = bhA / bhB
    s = (sx + sy) / 2
    # 平移：让 _n 人物框左上角对齐原图人物框左上角
    ox = ba[0] - bb[0] * s
    oy = ba[1] - bb[1] * s
    return {
        'base': base,
        'orig_size': [wa, ha],
        'n_size': [wb, hb],
        'scale': round(s, 6),
        'scale_xy': [round(sx, 6), round(sy, 6)],
        'offset': [round(ox, 2), round(oy, 2)],
        'bbox_orig': list(ba),
        'bbox_n': list(bb),
        'aspect_xy_err': round(abs(sx - sy) / max(sx, sy) * 100, 2),
    }


# 先做用户点名的那一对
r = compute_pair('ougen_8')
print('=== ougen_8 ===')
print(json.dumps(r, ensure_ascii=False, indent=1))

if r:
    # 验证：把 _n 按参数变换后，人物框是否与原图重合
    ia = Image.open(os.path.join(PV, 'ougen_8.png'))
    ib = Image.open(os.path.join(PV, 'ougen_8_n.png'))
    s = r['scale']
    ox, oy = r['offset']
    nw, nh = int(round(ib.size[0] * s)), int(round(ib.size[1] * s))
    ib2 = ib.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new('RGBA', ia.size, (0, 0, 0, 0))
    canvas.paste(ib2, (int(round(ox)), int(round(oy))))
    C = np.asarray(canvas)
    bc = bbox_alpha(C)
    ba = r['bbox_orig']
    print()
    print('=== 变换后包围盒对比 ===')
    print(f'  原图人物框 : {ba}')
    print(f'  _n 变换后  : {bc}')
    if bc:
        dx0, dy0 = abs(bc[0] - ba[0]), abs(bc[1] - ba[1])
        dx1, dy1 = abs(bc[2] - ba[2]), abs(bc[3] - ba[3])
        print(f'  误差: 左上({dx0},{dy0})  右下({dx1},{dy1}) 像素')
        tol = max(4, int(max(ba[2] - ba[0], ba[3] - ba[1]) * 0.02))
        ok = max(dx0, dy0, dx1, dy1) <= tol
        print(f'  容差 {tol}px ⇒ {"✅ 对齐成立" if ok else "❌ 有偏差"}')

# 全库扫描：统计有多少对能用同一方案
print()
print('=== 全库扫描（前 40 对算参数，看 succeed 比例）===')
paint = {f[:-4] for f in os.listdir(PV)
         if f.endswith('.png') and '_face' not in f}
pairs = [k[:-2] for k in paint if k.endswith('_n') and k[:-2] in paint]
print(f'配对总数: {len(pairs)}')
ok_cnt = 0
bad_aspect = []
for b in pairs[:40]:
    rr = compute_pair(b)
    if not rr:
        continue
    if rr['aspect_xy_err'] < 3.0:
        ok_cnt += 1
    else:
        bad_aspect.append((b, rr['aspect_xy_err']))
print(f'  前 40 对里 sx/sy 差异 < 3% 的: {ok_cnt}')
if bad_aspect:
    print('  sx/sy 差异大的（人物框比例不一致，可能有形变）:')
    for b, e in bad_aspect[:8]:
        print(f'    {b:28s} {e:.1f}%')