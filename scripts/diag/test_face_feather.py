"""验证：给贴片加羽化后，在无背景版上是否还能看出矩形边界。

## 现状（实测）
```
贴片 alpha=255 占比 100%、边缘均值 255 ⇒ 矩形不透明块
原图该区域 alpha 也是 100% 不透明 ⇒ 没有 alpha 可作 mask
⇒ 贴到无背景版上（那里内容不同）矩形块显形
```

## 页面已有羽化（patchCss.mask = radial-gradient(62% 62%, ...)）
```
radial-gradient(62% 62%, rgb(0,0,0) 72%, rgba(0,0,0,0) 100%)
⇒ 中心 72% 完全不透明，到 100% 渐变到透明
⇒ 边缘应该被羽化掉
```

## 要验证
羽化是否真的覆盖到矩形边缘。若 mask 的 100% 位置 = 元素边界，则矩形角仍可见
（radial 是椭圆，四个角在 70.7% 半径处，72% 才开始淡出 ⇒ **角落残留**）。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(ROOT, '.diag', 'feather_test.png')

slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

# 模拟页面当前的 radial-gradient(62% 62%, black 72%, transparent 100%)
W = H = 240
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
cx, cy = W / 2.0, H / 2.0
rx, ry = W * 0.62, H * 0.62          # 62% 62% 是半径（相对元素尺寸）
# CSS radial-gradient(62% 62%, ...) 的 62% 指半径 = 62% 的元素宽/高
rx, ry = W * 0.62, H * 0.62
d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
# 0..0.72 全不透明，0.72..1.0 线性淡出
alpha = np.clip((1.0 - d) / (1.0 - 0.72), 0.0, 1.0)

print('=== 当前 mask 的覆盖分析 ===')
print(f'  radial-gradient(62% 62%, black 72%, transparent 100%)')
print(f'  半径 rx={rx:.0f}px ry={ry:.0f}px（相对 {W}x{H} 元素）')
print()
for name, (px, py) in {
    '中心': (cx, cy),
    '边中点(右)': (W - 1, cy),
    '边中点(上)': (cx, 0),
    '角(右下)': (W - 1, H - 1),
}.items():
    dd = np.sqrt(((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2)
    a = float(np.clip((1.0 - dd) / (1.0 - 0.72), 0.0, 1.0))
    print(f'  {name:12s} d={dd:.3f}  alpha={a:.3f}  {"❌残留" if a > 0.05 else "✅透明"}')

print()
print('=== 结论 ===')
corner_d = np.sqrt(((W - 1 - cx) / rx) ** 2 + ((H - 1 - cy) / ry) ** 2)
print(f'  角落 d={corner_d:.3f} > 1.0 ⇒ 落在 100% 之外')
print(f'  ⇒ 角落**已经全透明**，但四条边的中点 d≈{(1-cx/rx):.2f}..1.0')
print(f'  ⇒ 边中点附近仍有 alpha>0.05 的残留')

# 生成对比图：原样 vs 当前mask vs 更强mask
base = Image.open(os.path.join(PV, 'ougen_8_face1.png')).convert('RGBA').resize((W, H), Image.LANCZOS)
arr = np.asarray(base).astype(np.float32)

variants = []
variants.append(('原样(无mask)', arr.copy()))
a1 = arr.copy(); a1[:, :, 3] *= alpha; variants.append(('当前 62%/72%', a1))
# 更强：50% 半径，40% 开始淡出
rx2, ry2 = W * 0.50, H * 0.50
d2 = np.sqrt(((xx - cx) / rx2) ** 2 + ((yy - cy) / ry2) ** 2)
alpha2 = np.clip((1.0 - d2) / (1.0 - 0.40), 0.0, 1.0)
a2 = arr.copy(); a2[:, :, 3] *= alpha2; variants.append(('加强 50%/40%', a2))

sheet = Image.new('RGB', (W * len(variants), H + 24), (26, 28, 34))
dr = ImageDraw.Draw(sheet)
for i, (nm, v) in enumerate(variants):
    im = Image.fromarray(np.clip(v, 0, 255).astype(np.uint8), 'RGBA')
    bg = Image.new('RGB', (W, H), (40, 90, 40))     # 绿底模拟"无背景版露出的背景"
    bg.paste(im, (0, 0), im)
    sheet.paste(bg, (i * W, 24))
    dr.text((i * W + 4, 6), nm, fill=(240, 240, 240))
sheet.save(OUT)
print()
print(f'已生成对比图: {OUT} ({os.path.getsize(OUT)//1024} KB)')
print('（绿底 = 模拟无背景版露出的内容；看哪个变体的矩形边界消失）')
