# -*- coding: utf-8 -*-
"""ghost_rect_metrics.py — 「画面里有没有一块规整矩形异样区」的纯像素度量（可复用）。

## 为什么要单独成模块
2026-11-18 那轮所有判据都栽在同一件事上：**判据落在 drawable 坐标**，而坐标对了不等于
画面就对（g19 文档已证 ArtMesh26 恒 op=0/vis=0，它根本不被绘制）。
本模块把判据搬到**合成后的像素**上，且只输出数字，不输出图片（`shot_budget` 的看图预算规则）。

## 三条度量（互相独立，任一条强都不足以下结论，必须交叉）
```
grid(path, n)         n×n 网格的平均色 / 平均亮度 / 不透明覆盖率
rect_candidates(...)  找「规整矩形」：**基于边缘峰**（最强 2 竖峰 + 2 横峰围框）
                      ⇒ 规整矩形的定义性特征就是「边界笔直」，直接找直边最稳
                      ⇒ 过滤：面积 2%~85% / 长宽比 0.2~5 / 框内外亮度差 ≥8
                      ⚠️ 旧实现用「局部中值偏差 + 连通块」，在合成阳性样本上
                         返回 0 个（自检 P1/P2/P3 全 FAIL）⇒ 已重写。
                         那次失效使 2026-11-18 所有 `rects=0` 的读数作废。
edges(...)            边缘集中度：最强 3 列/行占总边缘能量的比例
                      自然画面 ≈0.04~0.30；一条贯穿的直边矩形边 ≈0.8
                      （自检标定：P1/P2/P3 均 0.80~0.83，N1 渐变 0.013，N2 真实帧 0.040）
```

**判据自检（必须先跑，不过就别信任何读数）**：
`py -3 scripts/diag/selftest_ghost_rect_metrics.py` → 期望 `SELFTEST OK (5/5 pass)`

用法（被探针 import）：
```
from ghost_rect_metrics import grid, rect_candidates, edges, summarize
print(summarize('a.png'))
```
命令行：`py -3 scripts/diag/ghost_rect_metrics.py a.png [b.png --diff]`
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from PIL import Image  # noqa: E402

WORK_EDGE = 320     # 度量统一在 320 长边上做：够看出矩形，且快到可以逐档跑 15 档


def _open(path, max_edge=WORK_EDGE):
    im = Image.open(path)
    im = im.convert('RGBA')
    if max(im.size) > max_edge:
        k = float(max_edge) / max(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    return im


def grid(path, n=3, max_edge=WORK_EDGE):
    """n×n 网格：每格的平均 RGB、亮度、alpha 覆盖率。"""
    import numpy as np
    im = _open(path, max_edge)
    w, h = im.size
    A = np.asarray(im, dtype=np.float32)
    rgb, al = A[:, :, :3], A[:, :, 3] / 255.0
    out = []
    for by in range(n):
        for bx in range(n):
            x0, x1 = int(w * bx / n), int(w * (bx + 1) / n)
            y0, y1 = int(h * by / n), int(h * (by + 1) / n)
            r = rgb[y0:y1, x0:x1]
            a = al[y0:y1, x0:x1]
            out.append({
                'cell': [bx, by],
                'rgb': [round(float(r[:, :, c].mean()), 1) for c in range(3)],
                'lum': round(float((r.mean(axis=2) * a).sum() / max(1e-6, a.sum())), 1),
                'cov': round(float((a > 0.02).mean()), 3),
            })
    return out


def _blocks(mask, min_area, w, h):
    """4 邻接连通块（纯 numpy+python，避免引入 scipy）。"""
    seen = [[False] * w for _ in range(h)]
    res = []
    for y in range(h):
        for x in range(w):
            if not mask[y][x] or seen[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            pts = []
            while stack:
                cx, cy = stack.pop()
                pts.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and mask[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if len(pts) >= min_area:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                res.append((min(xs), min(ys), max(xs), max(ys), len(pts)))
    return res


def edge_profile(path, max_edge=WORK_EDGE):
    """列/行边缘能量曲线（相对量，最大值归一）。"""
    import numpy as np
    im = _open(path, max_edge)
    g = np.asarray(im.convert('L'), dtype=np.float32)
    a = np.asarray(im, dtype=np.float32)[:, :, 3] / 255.0
    valid = a > 0.05
    dx = np.abs(np.diff(g, axis=1)) * valid[:, 1:]
    dy = np.abs(np.diff(g, axis=0)) * valid[1:, :]
    colE = dx.sum(axis=0)
    rowE = dy.sum(axis=1)
    def norm(E):
        m = float(E.max()) if E.size else 0.0
        return (E / m) if m > 0 else E
    return norm(colE), norm(rowE)


def _peaks(E, rel=0.45, gap=3):
    """取显著峰的位置（索引）与峰强（归一化后的相对值）。"""
    import numpy as np
    if E.size == 0:
        return []
    thr = float(E.max()) * rel
    idx = np.where(E >= thr)[0]
    out = []
    for i in idx:
        if out and i - out[-1][0] <= gap:
            if E[i] > out[-1][1]:
                out[-1] = (int(i), float(E[i]))
        else:
            out.append((int(i), float(E[i])))
    return out


def rect_candidates(path, n=3, max_edge=WORK_EDGE, k=6.0, min_frac=0.02, fill_min=0.7):
    """找「规整矩形」候选块 —— **基于边缘峰**，不用模糊中值。

    ## 为什么改（2026-11-30，阳性对照逼出来的）
    旧实现（局部中值偏差 + 连通块）在合成阳性样本上返回 **0 个**（`selftest_ghost_rect_metrics.py`
    的 P1/P2/P3 全 FAIL）⇒ 它对「本来就在找的东西」完全抓不到，所有 `rects=0` 读数因此无效。
    而同一批样本上 `edges()` 的区分力是干净的：

    ```
    P1 亮矩形   col=0.825 row=0.825
    P2 暗矩形   col=0.827 row=0.827
    P3 半透明   col=0.799 row=0.801
    N1 渐变     col=0.013 row=0.019
    N2 真实帧   col=0.040 row=0.264
    ```

    ⇒ 「规整矩形」的**定义性特征就是边界笔直**，直接找边缘峰即可：
       最强的 2 条竖峰 + 2 条横峰围成的框 = 候选矩形。

    ## 判据
    ```
    至少 2 条竖峰（相对 ≥0.45）且 2 条横峰 ⇒ 形成一个框
    框面积占比 ≥ min_frac、长宽比 0.2~5      ⇒ 形状像「缩小版角色」
    框内亮度与框外亮度差 ≥ 8                  ⇒ 框是「另一块内容」而不是空框
    ```
    """
    import numpy as np
    im = _open(path, max_edge)
    w, h = im.size
    colE, rowE = edge_profile(path, max_edge)
    cp, rp = _peaks(colE, 0.45), _peaks(rowE, 0.45)
    out = []
    if len(cp) < 2 or len(rp) < 2:
        return out
    # 取最强的两竖 + 两横（已按位置排序，取首尾各一，再取次强）
    def widest(ps):
        return ps[0][0], ps[-1][0]
    x0, x1 = widest(cp)
    y0, y1 = widest(rp)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return out
    g = np.asarray(im.convert('L'), dtype=np.float32)
    inner = g[y0:y1 + 1, x0:x1 + 1]
    mask_out = np.ones_like(g, dtype=bool)
    mask_out[y0:y1 + 1, x0:x1 + 1] = False
    lum_d = float(inner.mean() - g[mask_out].mean()) if mask_out.any() else 0.0
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    area_frac = (bw * bh) / float(w * h)
    ar = bw / float(bh)
    if area_frac < min_frac or area_frac > 0.85:
        # 上限 0.85：自检的 N1（纯渐变）会把**画布四边的边界**当成两条竖峰+两条横峰，
        # 围出一个 0.98 面积、贴满四边的「框」⇒ 假阳性（实测）。
        # 「缩小版角色」按定义不会占满画布，用 0.85 一刀切掉这一整类。
        return out
    if ar < 0.2 or ar > 5.0:
        return out
    if abs(lum_d) < 8.0:
        return out
    out.append({
        'bbox': [x0, y0, x1, y1],
        'bbox_frac': [round(x0 / w, 3), round(y0 / h, 3), round(x1 / w, 3), round(y1 / h, 3)],
        'area_frac': round(area_frac, 4),
        'fill': 1.0,                       # 由直边围成 ⇒ 定义上就是满框
        'ar': round(ar, 2),
        'lum_delta': round(lum_d, 1),
        'colPeaks': [(round(p[0] / float(w), 3), round(p[1], 3)) for p in cp[:4]],
        'rowPeaks': [(round(p[0] / float(h), 3), round(p[1], 3)) for p in rp[:4]],
    })
    return out


def edges(path, max_edge=WORK_EDGE):
    """边缘集中度：笔直四边形边界会让「最强的那几列/行」吃掉大部分边缘能量。

    返回 `col_peak_frac` / `row_peak_frac` = 最强的 3 列(行)边缘能量占总能量的比例。
    对照：自然画面 ≈ 0.05~0.12；一条贯穿全高的直边 ≈ 0.4+。
    """
    import numpy as np
    im = _open(path, max_edge)
    g = np.asarray(im.convert('L'), dtype=np.float32)
    a = np.asarray(im, dtype=np.float32)[:, :, 3] / 255.0
    valid = a > 0.05
    dx = np.abs(np.diff(g, axis=1))
    dy = np.abs(np.diff(g, axis=0))
    vx = dx * valid[:, 1:]
    vy = dy * valid[1:, :]
    colE = vx.sum(axis=0)
    rowE = vy.sum(axis=1)
    def frac(E):
        tot = float(E.sum())
        if tot <= 0:
            return 0.0
        top = np.sort(E)[-3:].sum()
        return round(float(top / tot), 4)
    return {'col_peak_frac': frac(colE), 'row_peak_frac': frac(rowE)}


def summarize(path, n=3):
    r = {'file': os.path.basename(path)}
    with Image.open(path) as im:
        r['size'] = '%dx%d' % im.size
    r['kb'] = round(os.path.getsize(path) / 1024.0, 0)
    r['grid'] = grid(path, n)
    r['rects'] = rect_candidates(path)
    r['edges'] = edges(path)
    return r


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('img')
    ap.add_argument('--diff', default=None)
    ap.add_argument('--grid', type=int, default=3)
    a = ap.parse_args()
    d = summarize(a.img, a.grid)
    print(json.dumps(d, ensure_ascii=False, indent=1))
    if a.diff:
        import numpy as np
        ia = np.asarray(_open(a.img), dtype=np.int16)
        ib = np.asarray(_open(a.diff), dtype=np.int16)
        if ia.shape != ib.shape:
            print('维度不同，跳过 diff')
            return
        dd = np.abs(ia - ib).sum(axis=2)
        m = dd > 24
        print('差异像素占比: %.2f%%' % (100.0 * m.mean()))
        if m.any():
            ys, xs = np.nonzero(m)
            h, w = m.shape
            print('差异包围盒(比例): [%.2f, %.2f, %.2f, %.2f]'
                  % (xs.min() / w, ys.min() / h, xs.max() / w, ys.max() / h))


if __name__ == '__main__':
    main()
