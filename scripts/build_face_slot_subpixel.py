"""亚像素偏移：用抛物线拟合求 dx/dy 的小数部分。

## 为什么要亚像素
实测 dx 分布 0(925)/1(1001)/2(268)、dy 0(779)/1(1011)/2(412)
⇒ 真实偏移是**连续小数**，整数取整后落在 0/1/2 三档
⇒ 用 cv2.matchTemplate 的峰值邻域做抛物线拟合可得小数偏移

## 方法
对每个贴片，在 TM_CCOEFF_NORMED 响应图上取峰值 3x3 邻域，
沿 x/y 各做一次抛物线拟合：d = 0.5*(f(-1)-f(+1)) / (f(-1)-2f(0)+f(+1))
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cv2
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(PV, 'face_slot_subpixel.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

SEARCH = 6          # 亚像素只需小搜索窗（真实偏差 ≤2px）


def load_gray(p):
    data = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)


def parab(f_m1, f_0, f_p1):
    """抛物线顶点距中心的偏移，返回 [-0.5, 0.5]"""
    den = f_m1 - 2 * f_0 + f_p1
    if abs(den) < 1e-9:
        return 0.0
    d = 0.5 * (f_m1 - f_p1) / den
    return float(max(-0.5, min(0.5, d)))


rows = []
keys = [k for k, r in slots.items()
        if isinstance(r, dict) and 'slot_pct' in r
        and os.path.isfile(os.path.join(PV, k + '.png'))
        and os.path.isfile(os.path.join(PV, k + '_face1.png'))]
print(f'待测: {len(keys)} 个', flush=True)

for idx, key in enumerate(keys):
    rec = slots[key]
    mp = os.path.join(PV, key + '.png')
    fp = os.path.join(PV, key + '_face1.png')
    try:
        mi = load_gray(mp)
        fi = load_gray(fp)
    except Exception:
        continue
    if mi is None or fi is None:
        continue
    H, W = mi.shape
    p = rec['slot_pct']
    x0 = int(round(W * p[0] / 100))
    y0 = int(round(H * p[1] / 100))
    bw = max(4, int(W * p[2] / 100))
    bh = max(4, int(H * p[3] / 100))
    x0 = max(0, min(x0, W - 2))
    y0 = max(0, min(y0, H - 2))
    bw = min(bw, W - x0)
    bh = min(bh, H - y0)
    if bw < 10 or bh < 10:
        continue
    sc = 1.0
    if bw > 400 or bh > 400:
        sc = 0.25
    tw, th = max(10, int(bw * sc)), max(10, int(bh * sc))
    tpl = cv2.resize(fi, (tw, th), interpolation=cv2.INTER_AREA)
    sx = max(0, x0 - SEARCH)
    sy = max(0, y0 - SEARCH)
    ex = min(W, x0 + bw + SEARCH)
    ey = min(H, y0 + bh + SEARCH)
    region = mi[sy:ey, sx:ex]
    if region.shape[0] < th + 2 or region.shape[1] < tw + 2:
        continue
    if sc != 1.0:
        region = cv2.resize(region,
                            (max(tw + 2, int(region.shape[1] * sc)),
                             max(th + 2, int(region.shape[0] * sc))),
                            interpolation=cv2.INTER_AREA)
    try:
        res = cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED)
    except Exception:
        continue
    _, maxv, _, (mx, my) = cv2.minMaxLoc(res)
    # 峰值邻域存在才能拟合
    fx = fy = 0.0
    if 0 < mx < res.shape[1] - 1 and 0 < my < res.shape[0] - 1:
        fx = parab(res[my, mx - 1], res[my, mx], res[my, mx + 1])
        fy = parab(res[my - 1, mx], res[my, mx], res[my + 1, mx])
    # 峰值原图坐标（含亚像素）
    bx = sx + (mx + fx) / sc
    by = sy + (my + fy) / sc
    # slot_pct 的浮点位置（不取整）
    fx0 = W * p[0] / 100
    fy0 = H * p[1] / 100
    rows.append({'key': key,
                 'dx': round(bx - fx0, 3), 'dy': round(by - fy0, 3),
                 'ncc': round(float(maxv), 3),
                 'w': bw, 'h': bh})
    if (idx + 1) % 300 == 0:
        print(f'  ... {idx+1}/{len(keys)}', flush=True)

dxs = np.array([r['dx'] for r in rows])
dys = np.array([r['dy'] for r in rows])
print()
print(f'样本: {len(rows)}')
print(f'dx: 中位 {np.median(dxs):+.2f}  mean {dxs.mean():+.3f}  std {dxs.std():.3f}  '
      f'p10 {np.percentile(dxs,10):+.2f}  p90 {np.percentile(dxs,90):+.2f}')
print(f'dy: 中位 {np.median(dys):+.2f}  mean {dys.mean():+.3f}  std {dys.std():.3f}  '
      f'p10 {np.percentile(dys,10):+.2f}  p90 {np.percentile(dys,90):+.2f}')
near0 = int(((np.abs(dxs) < 0.6) & (np.abs(dys) < 0.6)).sum())
print(f'|dx|<0.6 且 |dy|<0.6: {near0} ({near0/len(rows)*100:.1f}%)')
print()
print('偏移最大的 12 个（|dx|+|dy| 排序）：')
for r in sorted(rows, key=lambda x: -(abs(x['dx']) + abs(x['dy'])))[:12]:
    print(f"  {r['key']:24s} dx={r['dx']:+7.3f} dy={r['dy']:+7.3f} ncc={r['ncc']:.3f}")

json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print()
print(f'已写: {OUT}')