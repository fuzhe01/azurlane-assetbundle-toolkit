"""对 13 个异常槽位做像素级判读，区分「整张立绘」vs「脸部局部」。

## 我无法看图，用可量化的判据代替
① **与主图的相似度**：若贴片是整图缩放 ⇒ 与主图高度相似（NCC 高）
   若是脸部局部 ⇒ 只与主图的对应区域相似，与整图不相似
② **贴片内的肤色分布**：脸部局部 ⇒ 肤色集中在中心；整图 ⇒ 肤色分散（脸只占一小块）
③ **贴片宽高比 vs 主图宽高比**：整图缩放 ⇒ 比例接近主图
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
bad = []
for k, rec in slots.items():
    if not isinstance(rec, dict):
        continue
    p = rec.get('slot_pct')
    if not (isinstance(p, list) and len(p) == 4):
        continue
    w, h = float(p[2]), float(p[3])
    if w > 55 or h > 55:
        bad.append((k, rec, w, h))
bad.sort(key=lambda x: -(x[2] * x[3]))


def skin_mask(a):
    R, G, B, A = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    return (R > 95) & (G > 40) & (B > 20) & (R > G + 15) & (R > B + 15) & (A > 200)


def ncc(x, y):
    x = x.astype(np.float32).ravel()
    y = y.astype(np.float32).ravel()
    x = x - x.mean()
    y = y - y.mean()
    d = (np.linalg.norm(x) * np.linalg.norm(y))
    return float((x @ y) / d) if d > 1e-6 else 0.0


print(f'{"皮肤":20s} {"槽位%":14s} {"与主图NCC":>9s} {"宽高比差":>8s} {"肤色集中度":>9s} {"判定"}')
print('-' * 92)

for key, rec, w, h in bad:
    mp = os.path.join(PV, key + '.png')
    fp = os.path.join(PV, key + '_face1.png')
    if not (os.path.isfile(mp) and os.path.isfile(fp)):
        print(f'{key:20s} 缺文件')
        continue
    mi = Image.open(mp).convert('RGB')
    fi = Image.open(fp).convert('RGBA')
    # ① 与主图整图 NCC（贴片缩放到 48x48，主图缩到 48x48）
    a_patch = np.asarray(fi.convert('RGB').resize((48, 48), Image.LANCZOS))
    a_main = np.asarray(mi.resize((48, 48), Image.LANCZOS))
    c_all = ncc(a_patch, a_main)
    # ② 宽高比差
    ar_p = fi.size[0] / max(1, fi.size[1])
    ar_m = mi.size[0] / max(1, mi.size[1])
    ar_d = abs(ar_p - ar_m) / max(ar_p, ar_m) * 100
    # ③ 肤色集中度：肤色像素在贴片中的分布熵（越低越集中=脸）
    a_small = np.asarray(fi.resize((64, 64), Image.LANCZOS)).astype(np.float32)
    sm = skin_mask(a_small)
    if sm.sum() < 20:
        conc = -1.0
    else:
        ys, xs = np.where(sm)
        # 归一化标准差（越小越集中）
        conc = float(np.sqrt(xs.std() ** 2 + ys.std() ** 2) / 64.0)
    verdict = '整图' if c_all > 0.5 and ar_d < 25 else ('疑整图' if c_all > 0.35 else '脸部局部')
    print(f'{key:20s} {w:5.1f}%x{h:5.1f}% {c_all:9.3f} {ar_d:7.1f}% {conc:9.3f} {verdict}')

print()
print('判据说明：')
print('  与主图NCC > 0.5 且 宽高比差 < 25%  ⇒ 贴片是整图缩放（整张立绘）')
print('  肤色集中度 < 0.20                  ⇒ 肤色集中在中心（脸部局部）')
