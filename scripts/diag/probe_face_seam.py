"""终极验证：把贴片按 slot_px 贴到主图，看像素是否真的吻合。

## 判据（这是唯一能确认"位置对不对"的方法）
1. 取主图 = X.png，贴片 = X_face1.png
2. 按 `slot_px` 把贴片贴到主图对应位置
3. **检查贴片区域的边缘**：若位置正确，贴片边缘与主图原有脸部应**连续**
   （颜色差小）；若偏移，边缘会出现明显接缝（颜色突变）
4. 对比「偏移 +N px」时的接缝强度，位置正确的那一档应当最小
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


def seam_score(base, patch, x, y, w, h):
    """把 patch 贴到 (x,y,w,h)，算「贴片外框一圈」的颜色突变。
    位置正确时，框外一圈与框内边缘应连续 ⇒ score 小。
    """
    H, W = base.shape[:2]
    # 贴片缩放到目标框
    pi = Image.fromarray(patch).resize((max(1, w), max(1, h)), Image.LANCZOS)
    pa = np.asarray(pi).astype(np.float32)
    # 采「框内最外 2px」与「框外最内 2px」的均值差
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    inner = base[y0 + 2:y1 - 2, x0 + 2:x1 - 2].astype(np.float32)
    # 框外一圈（仅取与内侧相邻的 2px）
    ring = []
    if y0 - 2 >= 0:
        ring.append(base[y0 - 2:y0, x0:x1])
    if y1 + 2 <= H:
        ring.append(base[y1:y1 + 2, x0:x1])
    if x0 - 2 >= 0:
        ring.append(base[y0:y1, x0 - 2:x0])
    if x1 + 2 <= W:
        ring.append(base[y0:y1, x1:x1 + 2])
    if not ring:
        return None
    outer = np.concatenate([r.reshape(-1, r.shape[-1]) for r in ring], axis=0)
    # 用「贴片边缘」而不是「主图内侧」比较：贴片边缘 vs 主图框外
    pin = pa[2:-2, 2:-2].reshape(-1, pa.shape[-1])
    # 取贴片边缘一圈
    pedge = np.concatenate([
        pa[0:2, :].reshape(-1, pa.shape[-1]),
        pa[-2:, :].reshape(-1, pa.shape[-1]),
        pa[:, 0:2].reshape(-1, pa.shape[-1]),
        pa[:, -2:].reshape(-1, pa.shape[-1]),
    ], axis=0)
    # 比「贴片外缘均值」与「主图框外均值」的差
    return float(np.abs(pedge.mean(axis=0) - outer.mean(axis=0)).mean())


CASES = ['ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3']
for ck in CASES:
    base_p = os.path.join(PV, ck + '.png')
    pat_p = os.path.join(PV, ck + '_face1.png')
    if not (os.path.isfile(base_p) and os.path.isfile(pat_p)):
        print(f'{ck}: 缺文件')
        continue
    sl = slots.get(ck) or {}
    px = sl.get('slot_px')
    if not px:
        print(f'{ck}: 无 slot_px')
        continue
    B = np.asarray(Image.open(base_p).convert('RGB'))
    Pt = np.asarray(Image.open(pat_p).convert('RGB'))
    x, y, w, h = px

    print(f'\n=== {ck}  slot_px={px}  主图 {B.shape[1]}x{B.shape[0]}  '
          f'贴片 {Pt.shape[1]}x{Pt.shape[0]} ===')
    scores = []
    for dy in (-6, -4, -2, 0, 2, 4, 6):
        for dx in (-6, -4, -2, 0, 2, 4, 6):
            sc = seam_score(B, Pt, x + dx, y + dy, w, h)
            if sc is not None:
                scores.append((dx, dy, sc))
    if not scores:
        print('  无法计算')
        continue
    scores.sort(key=lambda t: t[2])
    best = scores[0]
    zero = next((s for s in scores if s[0] == 0 and s[1] == 0), None)
    print(f'  接缝最小的偏移: dx={best[0]:+d} dy={best[1]:+d}  score={best[2]:.3f}')
    if zero:
        print(f'  零偏移的 score: {zero[2]:.3f}  '
              f'（排名 {[i for i, s in enumerate(scores) if s[0] == 0 and s[1] == 0][0] + 1}/{len(scores)}）')
        if abs(best[0]) > 0 or abs(best[1]) > 0:
            gain = (zero[2] - best[2]) / max(1e-6, zero[2]) * 100
            print(f'  ⇒ 最佳偏移比零偏移好 {gain:.1f}%  '
                  f'{"（说明确实偏了）" if gain > 5 else "（差别很小，可视为对齐）"}')
        else:
            print(f'  ⇒ ✅ 零偏移就是最优，位置正确')