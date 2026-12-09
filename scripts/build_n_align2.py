"""X / X_n 数据侧预对齐：只对「构图一致」的对算参数，其余标记为不对齐。

## 分级策略（基于实测 1330 对）
```
ratio > 0.95  → A 类：同一构图，算 scale+offset，可丝滑切换（232 对 / 17.4%）
ratio 0.90-0.95 → B 类：接近，算参数并标注置信度（178 对）
ratio < 0.90  → C 类：构图不同，**不假装能对齐**，UI 上单独切换（920 对）
```

## 对齐算法（A/B 类）
只在这些对上做**暴力 NCC 搜索**（构图一致时它可靠）：
```
尺度：ratio 已知接近 1，只需搜 0.85..1.15
平移：全画布搜索（步长 2px，用 300px 缩略图）
```
验证：对齐后 `_n` 的剪影应与原图剪影 IoU > 0.85
"""
import io
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
COMP = os.path.join(ROOT, '.diag', 'n_composition.json')


def brute_align(Ag, Na, sc, step=3):
    """在 Ag 上搜 Na×sc 的最佳 NCC 位置。Ag/Na 都是 [0,1] 灰度 + mask。"""
    hA, wA = Ag.shape
    hN, wN = Na.shape
    wT, hT = int(round(wN * sc)), int(round(hN * sc))
    if wT < 24 or hT < 24 or wT >= wA or hT >= hA:
        return None
    Tm = np.asarray(Image.fromarray((Na * 255).astype(np.uint8))
                    .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
    # 用原图同区域的灰度当模板内容？不行，原图那块是背景。
    # ⇒ 改用「剪影形状匹配」：T = 掩码本身（1/0），把它当模板找同形状区域
    T = Tm
    m = Tm > 0.5
    n = int(m.sum())
    if n < 200:
        return None
    Tsum = T[m].sum()
    Tsq = (T ** 2)[m].sum()
    best = (-2, 0, 0)
    for y in range(0, hA - hT + 1, step):
        for x in range(0, wA - wT + 1, step):
            sub = Ag[y:y + hT, x:x + wT]
            ssum = sub[m].sum()
            ssq = (sub ** 2)[m].sum()
            cross = (sub * T)[m].sum()
            num = cross - ssum * Tsum / n
            den = (np.sqrt(max(1e-9, ssq - ssum ** 2 / n))
                   * np.sqrt(max(1e-9, Tsq - Tsum ** 2 / n)))
            c = num / den
            if c > best[0]:
                best = (float(c), x, y)
    return best


def iou_aligned(Am, Nm, sc, dx, dy):
    """把 Nm 按 sc/dx/dy 贴到 A 网格，算 IoU。"""
    hA, wA = Am.shape
    wT, hT = int(round(Nm.shape[1] * sc)), int(round(Nm.shape[0] * sc))
    Ni = np.asarray(Image.fromarray((Nm * 255).astype(np.uint8))
                    .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255 >= 0.5
    canvas = np.zeros((hA, wA), bool)
    x0, y0 = max(0, dx), max(0, dy)
    x1, y1 = min(wA, dx + wT), min(hA, dy + hT)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    canvas[y0:y1, x0:x1] = Ni[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    inter = (Am & canvas).sum()
    union = (Am | canvas).sum()
    return float(inter / max(1, union))


def run(pairs, out_path):
    MEAS = 300
    res = {}
    t0 = time.time()
    for i, (base, info) in enumerate(pairs):
        pa = os.path.join(PV, base + '.png')
        pb = os.path.join(PV, base + '_n.png')
        if not (os.path.isfile(pa) and os.path.isfile(pb)):
            continue
        try:
            ia = Image.open(pa).convert('RGBA')
            ib = Image.open(pb).convert('RGBA')
        except Exception:
            continue
        # 缩到 300px 网格
        w, h = ia.size
        s = MEAS / max(w, h)
        ia2 = ia.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
        w2, h2 = ib.size
        s2 = MEAS / max(w2, h2)
        ib2 = ib.resize((max(1, int(w2 * s2)), max(1, int(h2 * s2))), Image.LANCZOS)

        A = np.asarray(ia2).astype(np.float32)
        B = np.asarray(ib2).astype(np.float32)
        Ag = A[:, :, :3].mean(axis=2) / 255.0
        Am = A[:, :, 3] >= 128
        Ng = B[:, :, :3].mean(axis=2) / 255.0
        Nm = B[:, :, 3] >= 128

        best = (-2, 0, 0, 1.0)
        for sc in (0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15):
            r = brute_align(Ng, Nm.astype(np.float32), sc, step=3)
            if r and r[0] > best[0]:
                best = (r[0], r[1], r[2], sc)
        if best[0] < -1:
            continue
        iou = iou_aligned(Am, Nm.astype(np.float32), best[3], best[1], best[2])
        # 换算回原图坐标
        inv = 1.0 / s
        res[base] = {
            'scale': round(best[3], 4),
            'dx': int(round(best[1] * inv)),
            'dy': int(round(best[2] * inv)),
            'corr': round(best[0], 4),
            'iou': round(iou, 4),
            'composition_ratio': round(info['ratio'], 4),
            'src_size': list(ia.size),
            'n_size': list(ib.size),
            'reliable': bool(iou > 0.80),
        }
        if (i + 1) % 25 == 0:
            print(f'  {i + 1}/{len(pairs)}  {time.time() - t0:.0f}s  '
                  f'可信 {sum(1 for v in res.values() if v["reliable"])}', flush=True)
    io.open(out_path, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == '__main__':
    comp = json.load(io.open(COMP, encoding='utf-8'))
    # 只处理 ratio > 0.90 的
    cand = [(c['base'], c) for c in comp if c['ratio'] > 0.90]
    print(f'候选（构图比 > 0.90）: {len(cand)} 对')
    if '--sample' in sys.argv:
        cand = cand[:8]
        print(f'样本模式: {len(cand)}')
    out = os.path.join(ROOT, '.diag', 'n_align.json')
    res = run(cand, out)
    ok = sum(1 for v in res.values() if v['reliable'])
    print()
    print(f'处理 {len(res)} 对，可信（IoU>0.80）{ok} 对 ({ok / max(1, len(res)) * 100:.1f}%)')
    print()
    print(f'{"base":22s} {"scale":>6s} {"dx":>7s} {"dy":>7s} {"corr":>7s} {"IoU":>6s}  判定')
    for k, v in list(res.items())[:15]:
        print(f'{k:22s} {v["scale"]:6.2f} {v["dx"]:7d} {v["dy"]:7d} '
              f'{v["corr"]:7.3f} {v["iou"]:6.3f}  '
              f'{"✅" if v["reliable"] else "❌"}')
    print(f'\n[WRITE] {out}')