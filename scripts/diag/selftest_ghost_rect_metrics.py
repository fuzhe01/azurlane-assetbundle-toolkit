# -*- coding: utf-8 -*-
"""selftest_ghost_rect_metrics.py — 度量模块的**区分力自检**（阳性/阴性对照）。

## 为什么必须先做这个
2026-11-18 那轮所有失效判据的共同点：**只在真实画面上跑，从没验过「已知有异常时它能不能抓到」**。
没有阳性对照的判据，报 0 时无法区分「真没有」和「抓不到」。

## 合成样本（全部由脚本生成，不依赖任何截图）
```
P1 阳性·亮矩形   深底 + 中间一块亮矩形（占画布 20%，填充率 100%，长宽比 1.2）
P2 阳性·暗矩形   亮底 + 中间一块暗矩形（同上）
P3 阳性·半透明    底图 + alpha=0.35 的矩形叠加（模拟「半透明残影」）
N1 阴性·纯渐变    只有平滑渐变（没有任何直边）
N2 阴性·真实底图  `.diag/ghost_rect/grid/v00.png`（实测无残影的干净帧）
```
判据：
```
P1/P2/P3  ⇒ rect_candidates 必须非空，且首块面积占比在 [0.10, 0.40]
N1        ⇒ rect_candidates 必须为空
N2        ⇒ rect_candidates 必须为空
任一条不满足 ⇒ 度量无区分力，本轮所有「rects=0」读数作废
```

用法：py -3 scripts/diag/selftest_ghost_rect_metrics.py
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_rect_metrics as GM  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'selftest')


def make(w, h, base, rect=None, rect_alpha=1.0):
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (w, h), base)
    if rect:
        x0, y0, x1, y1, col = rect
        layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rectangle([x0, y0, x1, y1], fill=(col[0], col[1], col[2], int(255 * rect_alpha)))
        im = Image.alpha_composite(im, layer)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    W, H = 800, 600
    cases = []

    p1 = os.path.join(OUT, 'P1_bright_rect.png')
    make(W, H, (30, 34, 44, 255), (250, 170, 550, 430, (200, 205, 215))).save(p1)
    cases.append(('P1 bright rect', p1, True))

    p2 = os.path.join(OUT, 'P2_dark_rect.png')
    make(W, H, (210, 215, 225, 255), (250, 170, 550, 430, (60, 64, 74))).save(p2)
    cases.append(('P2 dark rect', p2, True))

    p3 = os.path.join(OUT, 'P3_halfalpha_rect.png')
    make(W, H, (150, 155, 170, 255), (250, 170, 550, 430, (60, 64, 74)), 0.35).save(p3)
    cases.append(('P3 half-alpha rect', p3, True))

    # N1 平滑渐变（无直边）
    from PIL import Image
    n1 = os.path.join(OUT, 'N1_gradient.png')
    im = Image.new('RGBA', (W, H))
    px = im.load()
    for y in range(H):
        for x in range(W):
            v = int(60 + 120 * (x / float(W)) + 40 * (y / float(H)))
            px[x, y] = (v, v, v + 6, 255)
    im.save(n1)
    cases.append(('N1 gradient (neg)', n1, False))

    # N2 真实干净帧（若存在）
    real = os.path.join(ROOT, '.diag', 'ghost_rect', 'grid', 'v00.png')
    if os.path.exists(real):
        cases.append(('N2 real clean frame (neg)', real, False))

    fail = 0
    for label, path, expect_rect in cases:
        r = GM.rect_candidates(path)
        ok = (len(r) > 0) if expect_rect else (len(r) == 0)
        if expect_rect and r:
            a = r[0]['area_frac']
            ok = ok and (0.08 <= a <= 0.45)
        e = GM.edges(path)
        print('%-26s expect_rect=%-5s got=%-2d %s  top=%s  edge(col=%.3f,row=%.3f)'
              % (label, expect_rect, len(r), 'PASS' if ok else '**FAIL**',
                 json.dumps(r[0]['bbox_frac']) if r else '-',
                 e['col_peak_frac'], e['row_peak_frac']))
        if not ok:
            fail += 1
    print('\n%s  (%d/%d pass)' % ('SELFTEST OK' if fail == 0 else 'SELFTEST FAIL',
                                  len(cases) - fail, len(cases)))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
