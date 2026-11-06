#!/usr/bin/env python3
"""全图扫描：找出所有「深色鞋状区域」的位置，不靠猜坐标。

## 为什么必须这样做
```
我上一版按 ArtMesh235(cx=-4.5)/ArtMesh845(cx=+5.6) 的 V 坐标算屏幕点，
结果右脚区深色占比 0.0%、变化 0.0% ⇒ **那个坐标上没有鞋**
⇒ 说明我拿 V→屏幕 的换算又错了（本项目历史坑 §286 记过四次）
```
## 本版做法（不换算、不猜）
```
① 把整张截图分成细网格，算出每格的「深色像素占比」（鞋/黑丝袜 = 深色）
② 输出深色占比 top-N 的格子坐标 —— 那就是"黑色的东西"在哪
③ 对比 shoe0 与 shoe1 的深色格分布差异
⇒ 直接看出「哪一处的深色消失了」
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

D = r'D:\azurlane-assetbundle-toolkit\.diag\shots2'

try:
    from PIL import Image
except Exception as e:
    print(f'✗ 需要 Pillow: {e}')
    sys.exit(1)

# 只在模型画布区域扫（跳过顶部工具栏）
GRID = 20          # 20×20 网格
DARK_TH = 100      # 平均亮度低于此算「深色」
SKIP_TOP = 0.10    # 跳过顶部 10%（工具栏）


def scan(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    y0 = int(h * SKIP_TOP)
    ih = h - y0
    cells = {}
    cw, ch = w / GRID, ih / GRID
    px = im.load()
    for gy in range(GRID):
        for gx in range(GRID):
            x0 = int(gx * cw); x1 = int((gx + 1) * cw)
            yy0 = y0 + int(gy * ch); yy1 = y0 + int((gy + 1) * ch)
            n = 0; dark = 0
            for y in range(yy0, min(yy1, h), 3):
                for x in range(x0, min(x1, w), 3):
                    p = px[x, y]
                    n += 1
                    if (p[0] + p[1] + p[2]) / 3 < DARK_TH:
                        dark += 1
            if n:
                cells[(gx, gy)] = dark / n
    return cells, (w, h), (cw, ch), y0


def main():
    p0 = os.path.join(D, 'shoe0.png')
    p1 = os.path.join(D, 'shoe1.png')
    for p in (p0, p1):
        if not os.path.isfile(p):
            print(f'✗ 缺 {p}')
            return 1

    c0, size, cwch, y0 = scan(p0)
    c1, _, _, _ = scan(p1)

    print('=' * 92)
    print(f'全图深色区域扫描（{GRID}×{GRID} 网格，跳过顶部 {int(SKIP_TOP*100)}%）')
    print(f'  图片尺寸 {size}  格大小 ≈ ({cwch[0]:.0f},{cwch[1]:.0f})')
    print('=' * 92)

    print('\n【① shoe0（ShoseOff=0）深色占比 top 15 格】')
    top0 = sorted(c0.items(), key=lambda x: -x[1])[:15]
    for (gx, gy), v in top0:
        cx = int((gx + 0.5) * cwch[0])
        cy = y0 + int((gy + 0.5) * cwch[1])
        print(f'  格({gx:>2},{gy:>2}) 屏幕≈({cx:>4},{cy:>4})  深色 {v*100:>5.1f}%')

    print('\n【② 深色占比「明显下降」的格（shoe0 → shoe1）】')
    drops = []
    for k, v0 in c0.items():
        v1 = c1.get(k, 0)
        if v0 - v1 > 0.05:               # 下降 >5 个百分点
            drops.append((k, v0, v1, v0 - v1))
    drops.sort(key=lambda x: -x[3])
    if not drops:
        print('  **没有明显下降的格**')
    for (gx, gy), v0, v1, dv in drops[:15]:
        cx = int((gx + 0.5) * cwch[0])
        cy = y0 + int((gy + 0.5) * cwch[1])
        print(f'  格({gx:>2},{gy:>2}) 屏幕≈({cx:>4},{cy:>4})  '
              f'{v0*100:>5.1f}% → {v1*100:>5.1f}%  (Δ{dv*100:.1f})')

    print('\n【③ 深色占比「明显上升」的格】')
    ups = []
    for k, v1 in c1.items():
        v0 = c0.get(k, 0)
        if v1 - v0 > 0.05:
            ups.append((k, v0, v1, v1 - v0))
    ups.sort(key=lambda x: -x[3])
    if not ups:
        print('  **没有明显上升的格**')
    for (gx, gy), v0, v1, dv in ups[:10]:
        cx = int((gx + 0.5) * cwch[0])
        cy = y0 + int((gy + 0.5) * cwch[1])
        print(f'  格({gx:>2},{gy:>2}) 屏幕≈({cx:>4},{cy:>4})  '
              f'{v0*100:>5.1f}% → {v1*100:>5.1f}%  (Δ+{dv*100:.1f})')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 下降格 = 「鞋消失的地方」；若有 **两处相距较远的下降格** ⇒ 两只鞋都变了
  · 若只有一处 ⇒ 只有一只
  · 上升格 = 「裸足/丝袜露出来的地方」（可能与下降格成对出现）''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
