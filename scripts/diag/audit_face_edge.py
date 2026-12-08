"""位置已证明准确（≤1px），那"细微差别"来自什么？

## 剩余嫌疑
A. **贴片边缘没有羽化**：贴片是从画布硬裁的矩形，贴上去后边缘是硬切口
   （即使像素对齐，视觉上也能看出"贴了一块"）
B. **alpha 通道**：贴片边缘的 alpha 是否渐变，还是硬边
C. **色彩/伽马差异**：贴片与主图是否经过不同的处理链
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
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

CASES = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3']

print('=== A. 贴片 alpha 边缘是否羽化 ===')
print(f'{"皮肤":18s} {"尺寸":12s} {"alpha=255占比":>14s} {"边缘alpha均值":>14s} {"判定"}')
print('-' * 80)
for ck in CASES:
    pp = os.path.join(PV, ck + '_face1.png')
    if not os.path.isfile(pp):
        continue
    im = Image.open(pp).convert('RGBA')
    a = np.asarray(im)[:, :, 3]
    full = float((a >= 250).mean() * 100)
    # 边缘一圈（2px）
    edge = np.concatenate([a[0:2, :].ravel(), a[-2:, :].ravel(),
                           a[:, 0:2].ravel(), a[:, -2:].ravel()])
    em = float(edge.mean())
    judge = '硬边（alpha 全 255）' if em > 250 else f'边缘半透明（{em:.0f}）'
    print(f'{ck:18s} {im.size[0]}x{im.size[1]:<8} {full:13.1f}% {em:14.1f} {judge}')

print()
print('=== B. 贴片 vs 主图同区域的色彩差（在 alpha 全不透明处）===')
print(f'{"皮肤":18s} {"重叠像素":>12s} {"平均通道差":>12s} {"最大差":>8s}')
print('-' * 66)
for ck in CASES:
    bp = os.path.join(PV, ck + '.png')
    pp = os.path.join(PV, ck + '_face1.png')
    if not (os.path.isfile(bp) and os.path.isfile(pp)):
        continue
    sl = slots.get(ck) or {}
    px = sl.get('slot_px')
    if not px:
        continue
    x, y, w, h = px
    B = np.asarray(Image.open(bp).convert('RGBA'))
    P = np.asarray(Image.open(pp).convert('RGBA').resize((w, h), Image.LANCZOS))
    H, W = B.shape[:2]
    if y + h > H or x + w > W:
        continue
    sub = B[y:y + h, x:x + w]
    # 只比两边都不透明的像素
    m = (sub[:, :, 3] >= 250) & (P[:, :, 3] >= 250)
    if m.sum() < 100:
        print(f'{ck:18s} 重叠像素不足')
        continue
    d = np.abs(sub[:, :, :3].astype(np.int16) - P[:, :, :3].astype(np.int16))[m]
    print(f'{ck:18s} {m.sum():12,d} {d.mean():12.2f} {d.max():8d}')

print()
print('=== C. 页面叠贴片时用的是什么混合 ===')
src = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
i = src.find("id=\"facePatch\"")
if i < 0:
    i = src.find("'facePatch'")
if i > 0:
    seg = src[max(0, i - 700):i + 300]
    for ln in seg.split('\n'):
        if any(k in ln for k in ('facePatch', 'position', 'z-index', 'mix', 'opacity',
                                 'pointer-events', 'transform')):
            print('  ' + ln.strip()[:120])

print()
print('=== 结论 ===')
print('A 若"硬边"，则贴片边缘是直角切口 ⇒ 视觉上像"贴了一块"，')
print('B 若色彩差很大（>20），说明贴片与主图不是同一渲染链')
print('C 页面若未设 mix-blend / 未做边缘羽化 ⇒ 硬边可见')