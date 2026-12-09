"""快速版：用 cv2.matchTemplate 精确测量贴片相对 slot_pct 的真实偏移。

## 用户图2：原图的表情差分也有细微不贴合（像素级）
## 方法
把贴片当模板，在主图 slot_pct 附近 ±SEARCH 的搜索区里做 TM_CCOEFF_NORMED 匹配，
取峰值位置与 slot_pct 位置之差即真实偏移。
cv2 的 matchTemplate 是 C 实现，比逐像素 python 循环快 100 倍以上。

## 输出
Output/Paintings_v2/face_slot_offsets.json
  [{key, dx, dy, ncc0, nccBest, w, h}, ...]
  dx/dy = 真实位置 - slot_pct 位置（像素，原图坐标系）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cv2
import numpy as np

Image = None
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(PV, 'face_slot_offsets.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

SEARCH = 20        # ±20 像素搜索
SHRINK_BIG = 0.25  # 贴片 >400px 时降采样，避免 matchTemplate 过慢


def load_gray(p):
    data = np.fromfile(p, dtype=np.uint8)      # 支持中文路径
    return cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)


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
    x0 = int(W * p[0] / 100)
    y0 = int(H * p[1] / 100)
    bw = max(4, int(W * p[2] / 100))
    bh = max(4, int(H * p[3] / 100))
    x0 = max(0, min(x0, W - 2))
    y0 = max(0, min(y0, H - 2))
    bw = min(bw, W - x0)
    bh = min(bh, H - y0)
    if bw < 8 or bh < 8:
        continue
    # 大贴片降采样（matchTemplate 代价 ~ O(W*H*w*h)）
    sc = 1.0
    if bw > 400 or bh > 400:
        sc = SHRINK_BIG
    tw, th = max(8, int(bw * sc)), max(8, int(bh * sc))
    tpl = cv2.resize(fi, (tw, th), interpolation=cv2.INTER_AREA)
    # 搜索区
    sx = max(0, x0 - SEARCH)
    sy = max(0, y0 - SEARCH)
    ex = min(W, x0 + bw + SEARCH)
    ey = min(H, y0 + bh + SEARCH)
    region = mi[sy:ey, sx:ex]
    if region.shape[0] < th or region.shape[1] < tw:
        continue
    # 搜索区降采样到同尺度
    if sc != 1.0:
        region = cv2.resize(region,
                            (max(tw, int(region.shape[1] * sc)), max(th, int(region.shape[0] * sc))),
                            interpolation=cv2.INTER_AREA)
    try:
        res = cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED)
    except Exception:
        continue
    _, maxv, _, maxloc = cv2.minMaxLoc(res)
    # 原位分数（区域内 (x0-sx, y0-sy) 缩放后）
    px_in = int((x0 - sx) * sc)
    py_in = int((y0 - sy) * sc)
    ncc0 = float(res[py_in, px_in]) if (0 <= py_in < res.shape[0] and 0 <= px_in < res.shape[1]) else -1.0
    # 峰值位置 → 原图坐标
    bx = sx + maxloc[0] / sc
    by = sy + maxloc[1] / sc
    rows.append({'key': key, 'ncc0': round(ncc0, 3), 'nccBest': round(float(maxv), 3),
                 'dx': int(round(bx - x0)), 'dy': int(round(by - y0)),
                 'w': bw, 'h': bh})
    if (idx + 1) % 200 == 0:
        print(f'  ... {idx+1}/{len(keys)}', flush=True)

dxs = np.array([r['dx'] for r in rows])
dys = np.array([r['dy'] for r in rows])
print()
print('=== 相对 slot_pct 的最优偏移分布（像素）===')
print(f'  dx: 中位 {int(np.median(dxs))}  mean {dxs.mean():+.2f}  p10 {int(np.percentile(dxs,10))}  p90 {int(np.percentile(dxs,90))}')
print(f'  dy: 中位 {int(np.median(dys))}  mean {dys.mean():+.2f}  p10 {int(np.percentile(dys,10))}  p90 {int(np.percentile(dys,90))}')
same = int(((np.abs(dxs) <= 2) & (np.abs(dys) <= 2)).sum())
print(f'  |dx|<=2 且 |dy|<=2: {same}/{len(rows)} ({same/len(rows)*100:.1f}%)')
for th in (2, 3, 5, 10):
    n = int(((np.abs(dxs) > th) | (np.abs(dys) > th)).sum())
    print(f'  偏移 >{th}px: {n}')
print()
print('=== 偏移最大的 20 个 ===')
for r in sorted(rows, key=lambda x: -(abs(x['dx']) + abs(x['dy'])))[:20]:
    print(f"  {r['key']:24s} dx={r['dx']:+3d} dy={r['dy']:+3d} "
          f"ncc {r['ncc0']:.3f}->{r['nccBest']:.3f}  {r['w']}x{r['h']}")

json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print()
print(f'已写: {OUT}  ({len(rows)} 条)')