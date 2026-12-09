"""高精度重测：不用降采样，用小搜索窗 + 原分辨率。

## 之前的问题（用户实测发现）
```
dewenjun_2 槽位 2047x1489 > 400 ⇒ sc=0.25 降采样
在 1/4 精度下 dx=4.53 ⇒ 原图上可能是 4.53*4 ≈ 18px 的真实误差
用户目视："dewenjun_2 放大后发现表情差分还有比较大的误差"
```

## 本版
- **不降采样**（sc 恒 1.0）
- 搜索窗 ±8px（原分辨率下足够，因为粗测已给出大致位置）
- 用 matchTemplate 的 TM_CCOEFF_NORMED + 抛物线拟合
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
OUT = os.path.join(PV, 'face_slot_subpixel_hi.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
# 用粗测结果作为搜索中心，缩小窗口
coarse = {}
cp = os.path.join(PV, 'face_slot_subpixel.json')
if os.path.isfile(cp):
    for r in json.load(io.open(cp, encoding='utf-8')):
        coarse[r['key']] = r

SEARCH = 10          # ±10px（原分辨率，围绕粗测最优位置）


def load_gray(p):
    data = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)


def parab(a, b, c):
    den = a - 2 * b + c
    if abs(den) < 1e-9:
        return 0.0
    return float(max(-0.5, min(0.5, 0.5 * (a - c) / den)))


rows = []
keys = [k for k, r in slots.items()
        if isinstance(r, dict) and 'slot_pct' in r
        and os.path.isfile(os.path.join(PV, k + '.png'))
        and os.path.isfile(os.path.join(PV, k + '_face1.png'))]
print(f'待测: {len(keys)} 个（全原分辨率，无降采样）', flush=True)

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
    fx0 = W * p[0] / 100.0
    fy0 = H * p[1] / 100.0
    bw = max(4, int(round(W * p[2] / 100.0)))
    bh = max(4, int(round(H * p[3] / 100.0)))
    # 用粗测最优位置作为中心（若有）
    c = coarse.get(key)
    cx = fx0 + (c['dx'] if c else 0.0)
    cy = fy0 + (c['dy'] if c else 0.0)
    x0 = int(round(cx))
    y0 = int(round(cy))
    if bw < 8 or bh < 8 or x0 < 0 or y0 < 0 or x0 + bw > W or y0 + bh > H:
        # 越界直接跳过（不补）
        rows.append({'key': key, 'skip': 'oob', 'ncc': 0,
                     'dx': 0.0, 'dy': 0.0, 'w': bw, 'h': bh})
        continue
    tpl = fi if fi.shape == (bh, bw) else cv2.resize(fi, (bw, bh), interpolation=cv2.INTER_AREA)
    sx = max(0, x0 - SEARCH)
    sy = max(0, y0 - SEARCH)
    ex = min(W, x0 + bw + SEARCH)
    ey = min(H, y0 + bh + SEARCH)
    region = mi[sy:ey, sx:ex]
    if region.shape[0] < bh or region.shape[1] < bw:
        continue
    try:
        res = cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED)
    except Exception:
        continue
    _, maxv, _, (mx, my) = cv2.minMaxLoc(res)
    fx = fy = 0.0
    if 0 < mx < res.shape[1] - 1 and 0 < my < res.shape[0] - 1:
        fx = parab(res[my, mx - 1], res[my, mx], res[my, mx + 1])
        fy = parab(res[my - 1, mx], res[my, mx], res[my + 1, mx])
    bx = sx + mx + fx
    by = sy + my + fy
    rows.append({'key': key,
                 'dx': round(bx - fx0, 3), 'dy': round(by - fy0, 3),
                 'ncc': round(float(maxv), 4), 'w': bw, 'h': bh})
    if (idx + 1) % 200 == 0:
        print(f'  ... {idx+1}/{len(keys)}', flush=True)

ok = [r for r in rows if not r.get('skip')]
print()
print(f'有效样本: {len(ok)} / {len(rows)}')
if ok:
    dxs = np.array([r['dx'] for r in ok])
    dys = np.array([r['dy'] for r in ok])
    mag = np.sqrt(dxs ** 2 + dys ** 2)
    ncc = np.array([r['ncc'] for r in ok])
    print(f'偏移: dx 中位 {np.median(dxs):+.2f}  dy 中位 {np.median(dys):+.2f}')
    print(f'|offset|: 中位 {np.median(mag):.2f}  p90 {np.percentile(mag,90):.2f}  max {mag.max():.2f}')
    print(f'NCC: 中位 {np.median(ncc):.3f}  p10 {np.percentile(ncc,10):.3f}')
    print()
    print('分档:')
    for lo, hi in [(0,0.5),(0.5,1),(1,2),(2,5),(5,999)]:
        m = (mag >= lo) & (mag < hi)
        print(f'  {lo}-{hi}px: {int(m.sum())}')
    print()
    print('偏移最大的 15 个:')
    for r in sorted(ok, key=lambda x: -(x['dx']**2+x['dy']**2))[:15]:
        m = (r['dx']**2 + r['dy']**2) ** 0.5
        print(f"  {r['key']:24s} dx={r['dx']:+8.2f} dy={r['dy']:+8.2f} "
              f"= {m:7.2f}px  ncc={r['ncc']:.3f}  {r['w']}x{r['h']}")

json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print()
print(f'已写: {OUT}')