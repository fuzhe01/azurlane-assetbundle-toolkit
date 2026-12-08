"""接缝检测：把贴片贴到目标图上，量接缝处的梯度。

## 原理
贴片是从原图裁出的一块。若贴到正确位置且内容一致 ⇒ 接缝处像素连续（梯度小）。
若错位或内容不一致 ⇒ 接缝处出现突变（梯度大）。

这比 NCC 更能反映「人眼看到的偏移」，因为人眼抓的就是接缝。

## 对比四组
① 原图 + 贴片@槽位          （应该无缝 —— 同源）
② 无背景版 + 贴片@原槽位    （错位，应该有大缝）
③ 无背景版 + 贴片@align换算 （用户说仍不对 —— 量它到底多大缝）
④ 无背景版 + 贴片@最优位置  （理论最优 —— 作为该图内容下的下限）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cv2
import numpy as np

ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                       encoding='utf-8'))


def lg(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_GRAYSCALE)


def lgba(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_UNCHANGED)


def seam_score(base, patch, x, y):
    """把 patch 贴到 base 的 (x,y)，返回接缝处的平均梯度突变。

    做法：分别在「贴前」和「贴后」算一圈边界带上梯度，取差值。
    内容一致 ⇒ 差值≈0；不一致 ⇒ 差值大。
    """
    H, W = base.shape
    bh, bw = patch.shape
    if x < 0 or y < 0 or x + bw > W or y + bh > H:
        return None
    # 贴前边界带
    band = 3
    pre = base[max(0, y - band):y + bh + band, max(0, x - band):x + bw + band].astype(np.float32)
    comp = base.copy()
    comp[y:y + bh, x:x + bw] = patch
    post = comp[max(0, y - band):y + bh + band, max(0, x - band):x + bw + band].astype(np.float32)
    # 沿贴片四条边（内 1px 与外 1px）的差
    diffs = []
    for xx in range(bw):
        gx, gy = x + xx, y
        # 上边
        diffs.append(abs(float(comp[gy, gx]) - float(comp[gy - 1, gx])) if gy > 0 else 0.0)
        gy2 = y + bh - 1
        diffs.append(abs(float(comp[gy2, gx]) - float(comp[gy2 + 1, gx]))
                     if gy2 + 1 < H else 0.0)
    for yy in range(bh):
        gy = y + yy
        gx = x
        diffs.append(abs(float(comp[gy, gx]) - float(comp[gy, gx - 1])) if gx > 0 else 0.0)
        gx2 = x + bw - 1
        diffs.append(abs(float(comp[gy, gx2]) - float(comp[gy, gx2 + 1]))
                     if gx2 + 1 < W else 0.0)
    return float(np.mean(diffs))


def best_pos(base, patch, cx, cy, search=60):
    """在 (cx,cy) 附近找最优位置。"""
    H, W = base.shape
    bh, bw = patch.shape
    x0, y0 = int(round(cx)), int(round(cy))
    if x0 < 0 or y0 < 0 or x0 + bw > W or y0 + bh > H:
        return None
    sx = max(0, x0 - search)
    sy = max(0, y0 - search)
    ex = min(W, x0 + bw + search)
    ey = min(H, y0 + bh + search)
    region = base[sy:ey, sx:ex]
    if region.shape[0] < bh or region.shape[1] < bw:
        return None
    res = cv2.matchTemplate(region, patch, cv2.TM_CCOEFF_NORMED)
    _, mv, _, (mx, my) = cv2.minMaxLoc(res)
    return (sx + mx, sy + my, float(mv))


def run(key):
    rec = slots.get(key) or {}
    p = rec.get('slot_pct')
    if not p:
        print(f'{key}: 无槽位')
        return
    orig_p = os.path.join(PV, key + '.png')
    face_p = os.path.join(PV, key + '_face1.png')
    n_p = os.path.join(PV, key + '_n.png')
    if not (os.path.isfile(orig_p) and os.path.isfile(face_p)):
        print(f'{key}: 缺文件')
        return

    mo = lg(orig_p)
    fi = lg(face_p)
    Ho, Wo = mo.shape
    # 原图槽位
    ox = Wo * p[0] / 100.0
    oy = Ho * p[1] / 100.0
    bw = int(round(Wo * p[2] / 100.0))
    bh = int(round(Ho * p[3] / 100.0))
    tpl = cv2.resize(fi, (bw, bh), interpolation=cv2.INTER_AREA) if fi.shape != (bh, bw) else fi

    print(f'\n=== {key} ===')
    print(f'  主图 {Wo}x{Ho}  贴片 {fi.shape[1]}x{fi.shape[0]}  槽位 {bw}x{bh} @ ({ox:.1f},{oy:.1f})')

    # ① 原图 + 贴片@槽位
    s1 = seam_score(mo, tpl, int(round(ox)), int(round(oy)))
    print(f'  ① 原图 + 贴片@槽位        接缝梯度 = {s1:.3f}' if s1 is not None else '  ① 越界')

    if not os.path.isfile(n_p):
        print(f'  （无 _n 文件，跳过 ②③④）')
        return

    mn = lg(n_p)
    Hn, Wn = mn.shape
    print(f'  无背景版 {Wn}x{Hn}')

    # 找该皮肤的 bgVariants align
    al = None
    refW = refH = None
    for s in idx['ships']:
        for sk in (s.get('skins') or []):
            if str(sk.get('key')) == key:
                bv = (sk.get('bgVariants') or [{}])[0]
                al = bv.get('align')
                rs = bv.get('refSize')
                if rs:
                    refW, refH = rs
                break
    if not al:
        print('  无 align')
        return
    sc = al.get('scale', 1)
    tx, ty = al.get('tx', 0), al.get('ty', 0)
    rW = refW or Wo
    rH = refH or Ho

    # ② 无背景版 + 原槽位（未换算）
    s2 = seam_score(mn, cv2.resize(tpl, (bw, bh), interpolation=cv2.INTER_AREA)
                    if tpl.shape != (bh, bh) else tpl, int(round(ox)), int(round(oy)))
    print(f'  ② 无背景版 + 原槽位(未换算) 接缝梯度 = {s2:.3f}' if s2 is not None else '  ② 越界')

    # ③ 无背景版 + align 换算
    nx = (rW * p[0] / 100.0) * sc + tx
    ny = (rH * p[1] / 100.0) * sc + ty
    nw = int(round(rW * p[2] / 100.0 * sc))
    nh = int(round(rH * p[3] / 100.0 * sc))
    tpln = cv2.resize(fi, (nw, nh), interpolation=cv2.INTER_AREA)
    s3 = seam_score(mn, tpln, int(round(nx)), int(round(ny)))
    print(f'  ③ 无背景版 + align换算      接缝梯度 = {s3:.3f}' if s3 is not None else '  ③ 越界')
    print(f'     （换算后位置 ({nx:.1f},{ny:.1f}) 尺寸 {nw}x{nh}）')

    # ④ 无背景版 + 最优位置
    bp = best_pos(mn, tpln, nx, ny)
    if bp:
        bx, by, bv = bp
        s4 = seam_score(mn, tpln, bx, by)
        print(f'  ④ 无背景版 + 最优位置       接缝梯度 = {s4:.3f}  (ncc={bv:.4f})'
              if s4 is not None else '  ④ 越界')
        print(f'     （最优 ({bx},{by})，相对换算位置 dx={bx-nx:+.1f} dy={by-ny:+.1f}）')

    print()
    print('  判据：接缝梯度越小越好。①（同源）应接近 0；')
    print('        ③ 若明显大于 ①，说明 align 换算后内容仍不匹配（不是位置问题）。')


for k in ('ougen_8', 'missd', '2b'):
    run(k)
