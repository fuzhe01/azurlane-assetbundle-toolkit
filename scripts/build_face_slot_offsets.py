"""精确定位：用模板匹配找出每个贴片在主图中的真实位置，与 slot_pct 比较。

## 用户图2：原图的表情差分也有细微不贴合（像素级）
## 方法
在 slot_pct 附近 ±SEARCH 像素范围内做模板匹配，找最优偏移。
若最优偏移非零 => slot_pct 有系统偏差，可用这个偏移修正。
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
OUT = os.path.join(PV, 'face_slot_offsets.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

SEARCH = 20        # +-20 像素搜索
STEP = 1           # 像素步长


def ncc(x, y):
    x = x.astype(np.float32).ravel()
    y = y.astype(np.float32).ravel()
    x = x - x.mean()
    y = y - y.mean()
    d = np.linalg.norm(x) * np.linalg.norm(y)
    return float((x @ y) / d) if d > 1e-6 else -1.0


rows = []
keys = [k for k, r in slots.items()
        if isinstance(r, dict) and 'slot_pct' in r
        and os.path.isfile(os.path.join(PV, k + '.png'))
        and os.path.isfile(os.path.join(PV, k + '_face1.png'))]
print(f'待测: {len(keys)} 个')

for idx, key in enumerate(keys):
    rec = slots[key]
    mp = os.path.join(PV, key + '.png')
    fp = os.path.join(PV, key + '_face1.png')
    try:
        mi = Image.open(mp).convert('L')
        fi = Image.open(fp).convert('L')
    except Exception:
        continue
    W, H = mi.size
    p = rec['slot_pct']
    x0 = int(W * p[0] / 100)
    y0 = int(H * p[1] / 100)
    bw = max(4, int(W * p[2] / 100))
    bh = max(4, int(H * p[3] / 100))
    # 采样尺度：贴片过大时降采样，控制循环次数
    scale = 1.0
    while (bw * scale) > 160 or (bh * scale) > 160:
        scale *= 0.5
    tw = max(8, int(bw * scale))
    th = max(8, int(bh * scale))
    patch = np.asarray(fi.resize((tw, th), Image.LANCZOS), dtype=np.float32)
    # 搜索窗口（原图坐标）
    sx = max(0, x0 - SEARCH)
    sy = max(0, y0 - SEARCH)
    ex = min(W, x0 + bw + SEARCH)
    ey = min(H, y0 + bh + SEARCH)
    region = mi.crop((sx, sy, ex, ey))
    maxdx = max(0, (ex - sx) - bw)
    maxdy = max(0, (ey - sy) - bh)
    best = (-2.0, 0, 0)
    for dy in range(0, maxdy + 1, STEP):
        for dx in range(0, maxdx + 1, STEP):
            sub = region.crop((dx, dy, dx + bw, dy + bh)).resize((tw, th), Image.LANCZOS)
            c = ncc(np.asarray(sub, dtype=np.float32), patch)
            if c > best[0]:
                best = (c, dx, dy)
    ox = (sx + best[1]) - x0
    oy = (sy + best[2]) - y0
    rows.append({'key': key, 'ncc': round(best[0], 3), 'dx': int(ox), 'dy': int(oy),
                 'w': bw, 'h': bh})
    if (idx + 1) % 100 == 0:
        print(f'  ... {idx+1}/{len(keys)}', flush=True)

dxs = [r['dx'] for r in rows]
dys = [r['dy'] for r in rows]
print()
print('=== 相对 slot_pct 的最优偏移分布（像素）===')
print(f'  dx: 中位 {int(np.median(dxs))}  p10 {int(np.percentile(dxs,10))}  p90 {int(np.percentile(dxs,90))}')
print(f'  dy: 中位 {int(np.median(dys))}  p10 {int(np.percentile(dys,10))}  p90 {int(np.percentile(dys,90))}')
same = sum(1 for r in rows if abs(r['dx']) <= 2 and abs(r['dy']) <= 2)
print(f'  |dx|<=2 且 |dy|<=2 的: {same}/{len(rows)}')
nonzero = [r for r in rows if abs(r['dx']) > 2 or abs(r['dy']) > 2]
print(f'  偏移 >2px 的: {len(nonzero)}')
if nonzero:
    print()
    print('  偏移最大的 15 个:')
    for r in sorted(nonzero, key=lambda x: -(abs(x['dx']) + abs(x['dy'])))[:15]:
        print(f"    {r['key']:22s} dx={r['dx']:+d} dy={r['dy']:+d} ncc={r['ncc']:.3f} ({r['w']}x{r['h']})")

json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print()
print(f'已写: {OUT}')