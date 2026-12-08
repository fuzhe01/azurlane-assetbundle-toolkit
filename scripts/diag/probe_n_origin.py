"""回答用户第 3 问：`_n`（无背景版）是从原版抽离的，还是重新提取的？

## 判据（三条独立证据）
A. 源包里 `X_n` 与 `X` 是不是**两个独立 bundle**？
B. 两者的节点/图元数量差多少（少掉的正好是背景层吗）？
C. 像素级：`X_n` 是否是 `X` 的子集（背景区透明、人物区一致）？
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
AB = os.path.join(ROOT, 'files', 'AssetBundles', 'painting')


def probe(stem):
    """查源包里有没有这个 bundle。"""
    hits = []
    for d in ('painting', 'paintingface'):
        p = os.path.join(ROOT, 'files', 'AssetBundles', d)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f == stem or f.startswith(stem + '.') or f == stem + '.bundle':
                hits.append(f'{d}/{f}')
    return hits


print('=== A. 源包里 X 与 X_n 是否独立存在 ===')
cases = [('feiteliekaer_3', 'feiteliekaer_3_n'),
         ('gufeng', 'gufeng_n'),
         ('yixian_2', 'yixian_2_n'),
         ('aersasi_2', 'aersasi_2_n')]
for a, b in cases:
    ha, hb = probe(a), probe(b)
    print(f'  {a:22s} 源包: {ha[:2] if ha else "❌"}')
    print(f'  {b:22s} 源包: {hb[:2] if hb else "❌"}')
    print()

print('=== B. 产物像素对比（X vs X_n）===')
for a, b in cases:
    pa = os.path.join(PV, a + '.png')
    pb = os.path.join(PV, b + '.png')
    if not os.path.isfile(pa) or not os.path.isfile(pb):
        print(f'  {a} vs {b}: 文件缺失 ({os.path.isfile(pa)}, {os.path.isfile(pb)})')
        continue
    ia = Image.open(pa).convert('RGBA')
    ib = Image.open(pb).convert('RGBA')
    sa, sb = ia.size, ib.size
    print(f'  {a:22s} {sa[0]}x{sa[1]}')
    print(f'  {b:22s} {sb[0]}x{sb[1]}')
    if sa != sb:
        print(f'    ⚠️ 尺寸不同 ⇒ 不是同一张图关掉背景层')
        print()
        continue
    A = np.asarray(ia).astype(np.int16)
    B = np.asarray(ib).astype(np.int16)
    # alpha 对比：X_n 的透明区应该 ⊇ X 的透明区
    ta = A[:, :, 3] < 128
    tb = B[:, :, 3] < 128
    print(f'    X  透明像素: {ta.mean() * 100:.1f}%')
    print(f'    X_n 透明像素: {tb.mean() * 100:.1f}%')
    # X_n 比 X 多出来的透明区 = 被抽掉的背景
    extra = tb & ~ta
    print(f'    X_n 多出的透明区（=被抽掉的背景）: {extra.mean() * 100:.2f}%')
    # 人物区（两者都不透明）是否一致
    both = ~ta & ~tb
    if both.sum() > 0:
        diff = np.abs(A[:, :, :3] - B[:, :, :3])[both]
        print(f'    人物区（都不透明）像素数: {both.sum():,}')
        print(f'      平均通道差: {diff.mean():.2f}  最大: {diff.max()}')
        same = (diff.mean() < 1.0)
        print(f'      ⇒ {"✅ 人物区完全一致（同一张图抽掉背景）" if same else "❌ 人物区不同（重新提取）"}')
    print()