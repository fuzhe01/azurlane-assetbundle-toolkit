"""给 CG 算贴片槽位：`cg_slots.json`。

## 根因（本轮定位）
页面主图**优先用 `sk.cg`**（Spine 合成 CG），而 `face_slots.json` 的
`slot_pct` 是按 `Paintings_v2` 立绘算的 ⇒ **220 个皮肤**（同时有 cg 与 faces）
显示的是「CG + 立绘的贴片」⇒ 必然错位。

## 为什么不能直接复用立绘的 slot_pct
CG 与立绘是**不同的图**（Spine 合成 vs UI 图层合成）：
- 尺寸不同（yixian_2: CG 2400x2073 / 立绘 3583x3235）
- 人物位置/缩放可能不同
⇒ 必须对 CG **单独定位脸槽**。

## 定位办法（可靠且便宜）
CG 是 Spine 渲染出来的 ⇒ 人物的**脸**在 CG 里位置由 Spine 布局决定，
没有现成的槽位数据。但立绘的脸槽位置是已知的（`slot_px` 在立绘坐标系）。
⇒ **用图像匹配**：把立绘的脸槽区域当模板，在 CG 上搜索最佳位置/尺度。

## 判据
匹配到 corr > 0.5 才算定位成功（CG 与立绘的脸可能不完全一样）
"""
import io
import json
import os
import re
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
CG = os.path.join(ROOT, 'Output', 'CG_v2')
SLOTS = os.path.join(PV, 'face_slots.json')


def prep(p, n):
    """返回 (rgb, alpha, 原图尺寸)。⚠️ 第三项必须是**原图**尺寸，
    因为 slot_px 是原图坐标系。"""
    im = Image.open(p).convert('RGBA')
    orig = im.size
    w, h = orig
    s = n / max(w, h)
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3], a[:, :, 3], orig


def ncc_search(Ag, Tg, Tm, scales, step=2):
    """在 Ag 上搜 Tg（带掩码 Tm）最佳 NCC。"""
    hA, wA = Ag.shape
    best = (-2, 0, 0, 1.0)
    for sc in scales:
        wT = int(round(Tg.shape[1] * sc))
        hT = int(round(Tg.shape[0] * sc))
        if wT < 16 or hT < 16 or wT >= wA or hT >= hA:
            continue
        Ti = np.asarray(Image.fromarray(Tg.clip(0, 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32)
        Mi = np.asarray(Image.fromarray((Tm * 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
        m = Mi > 0.5
        npx = int(m.sum())
        if npx < 150:
            continue
        Tv = Ti.mean(axis=2)[m] / 255.0
        muT, sdT = Tv.mean(), Tv.std()
        if sdT < 1e-9:
            continue
        Tc = Tv - muT
        for y in range(0, hA - hT + 1, step):
            for x in range(0, wA - wT + 1, step):
                sub = Ag[y:y + hT, x:x + wT][m]
                sd = sub.std()
                if sd < 1e-9:
                    continue
                c = ((sub - sub.mean()) * Tc).mean() / (sd * sdT)
                if c > best[0]:
                    best = (float(c), x, y, sc)
    return best


def main(bases):
    slots = json.load(io.open(SLOTS, encoding='utf-8'))
    out = {}
    t0 = time.time()
    for i, base in enumerate(bases):
        cg_p = os.path.join(CG, base + '.png')
        pt_p = os.path.join(PV, base + '.png')
        sl = slots.get(base) or {}
        px = sl.get('slot_px')
        if not (os.path.isfile(cg_p) and os.path.isfile(pt_p)) or not px:
            continue
        x, y, w, h = px
        try:
            C_rgb, C_a, csize = prep(cg_p, 300)
            P_rgb, P_a, psize = prep(pt_p, 300)
        except Exception:
            continue
        # 立绘的脸槽区域（裁出来当模板）
        s = 300 / max(psize)
        sx, sy, sw, sh = int(x * s), int(y * s), int(w * s), int(h * s)
        if sx + sw > P_rgb.shape[1] or sy + sh > P_rgb.shape[0]:
            continue
        Tg = P_rgb[sy:sy + sh, sx:sx + sw]
        Tm = (P_a[sy:sy + sh, sx:sx + sw] >= 128).astype(np.float32)
        if Tm.sum() < 150:
            continue
        Ag = C_rgb.mean(axis=2) / 255.0
        r = ncc_search(Ag, Tg, Tm, [0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2], step=2)
        if r[0] < -1:
            continue
        corr, dx, dy, sc = r
        # ═══ 换算（2026-12-08 修正）═══
        # 模板在 300px 网格上的落点 (dx,dy) 是**左上角**；
        # 模板本身被放大了 sc 倍 ⇒ 它的**实际尺寸**在网格上是 (sw*sc, sh*sc)。
        # 换算到 CG 原图坐标：
        #   网格 → 原图：乘 (原图宽/网格宽)
        #   模板实际尺寸 → 原图：除 sc（因为模板被放大了）
        cs = csize[0] / C_rgb.shape[1]          # 原图/网格
        out[base] = {
            'corr': round(corr, 4),
            'scale': round(sc, 4),
            'x': int(round(dx * cs / sc)),      # 脸槽左上角在 CG 原图坐标
            'y': int(round(dy * cs / sc)),
            'w': int(round(sw * cs / sc)),
            'h': int(round(sh * cs / sc)),
            'cg_size': list(csize),
            'painting_size': list(psize),
            'matched': bool(corr > 0.5),
        }
        if (i + 1) % 20 == 0:
            print(f'  {i + 1}/{len(bases)}  {time.time() - t0:.0f}s', flush=True)
    return out


if __name__ == '__main__':
    idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                         'index.json'), encoding='utf-8'))
    both = []
    for s in idx.get('ships') or []:
        for x in (s.get('skins') or []):
            if x.get('cg') and x.get('faces'):
                both.append(str(x.get('key')))
    print(f'需要定位的（cg + faces）: {len(both)}')
    sample = '--sample' in sys.argv
    if sample:
        both = both[:10]
        print(f'样本模式 {len(both)}')
    res = main(both)
    ok = sum(1 for v in res.values() if v['matched'])
    print()
    print(f'处理 {len(res)}，匹配成功 {ok} ({ok / max(1, len(res)) * 100:.1f}%)')
    for k, v in list(res.items())[:12]:
        print(f'  {k:22s} corr={v["corr"]:.3f} scale={v["scale"]:.2f} '
              f'({v["x"]},{v["y"]}) {v["w"]}x{v["h"]}  {"✅" if v["matched"] else "❌"}')
    p = os.path.join(ROOT, '.diag', 'cg_slots.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print(f'\n[WRITE] {p}')

    # ═══ 挂进索引 ═══
    # 页面主图**优先用 sk.cg**（Spine 合成 CG），而 face_slots.json 的 slot_pct
    # 是按 Paintings_v2 立绘算的 ⇒ 220 个「cg + faces」的皮肤会拿立绘贴片贴到 CG 上，
    # 必然错位（本轮用户截图证实）。
    # ⇒ 给这些皮肤额外挂 `cgSlot`（CG 自己的脸槽像素框），页面按主图类型选槽位。
    IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
    if '--apply' in sys.argv and res:
        idx = json.load(io.open(IDX, encoding='utf-8'))
        n = 0
        for sh in idx.get('ships') or []:
            for sk in (sh.get('skins') or []):
                k = str(sk.get('key') or '')
                c = res.get(k)
                if c and c.get('matched'):
                    sk['cgSlot'] = {
                        'x': c['x'], 'y': c['y'], 'w': c['w'], 'h': c['h'],
                        'corr': c['corr'],
                    }
                    n += 1
        idx.setdefault('counts', {})['cgSlots'] = n
        io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(idx, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] 挂 cgSlot 到 {n} 个皮肤')
        print(f'  counts.cgSlots={n}')