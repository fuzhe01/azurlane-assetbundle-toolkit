"""朴素逐点 NCC（已验证 corr=0.7653 @ scale 0.8），扫全库判定同源比例。

## 已确认的算法事实
- FFT 版归一化有 bug（corr 出现 7267 这种值）⇒ 废弃
- 朴素逐点版：`ougen_8` 在 scale=0.80 时 corr=0.7653（合理区间）

## 判据调整
corr=0.77 说明「部分同源」——可能是：
· 同一张画的不同裁切（人物相同但背景处理不同）
· 或同一人物的不同画

⇒ 补一个独立判据：**`_n` 的剪影在匹配位置是否与原图内容边界吻合**
"""
import io
import json
import os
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


def prep(p, n):
    im = Image.open(p).convert('RGBA')
    w, h = im.size
    s = n / max(w, h)
    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[:, :, :3], a[:, :, 3]


def naive_ncc(Ag, T_rgb, Tm, scales, step=3):
    best = (-2, 0, 0, 1.0)
    for sc in scales:
        wT = int(round(T_rgb.shape[1] * sc))
        hT = int(round(T_rgb.shape[0] * sc))
        if wT < 20 or hT < 20 or wT >= Ag.shape[1] or hT >= Ag.shape[0]:
            continue
        Ti = np.asarray(Image.fromarray(T_rgb.clip(0, 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32)
        Mi = np.asarray(Image.fromarray((Tm * 255).astype(np.uint8))
                        .resize((wT, hT), Image.BILINEAR)).astype(np.float32) / 255
        Tg = Ti.mean(axis=2) / 255.0
        m = Mi > 0.5
        npx = int(m.sum())
        if npx < 200:
            continue
        Tv = Tg[m]
        muT, sdT = Tv.mean(), Tv.std()
        if sdT < 1e-9:
            continue
        Tcent = Tv - muT
        for y in range(0, Ag.shape[0] - hT + 1, step):
            for x in range(0, Ag.shape[1] - wT + 1, step):
                sub = Ag[y:y + hT, x:x + wT][m]
                sd = sub.std()
                if sd < 1e-9:
                    continue
                c = ((sub - sub.mean()) * Tcent).mean() / (sd * sdT)
                if c > best[0]:
                    best = (float(c), x, y, sc)
    return best


def run(bases, out_path, meas=260, step=3):
    res = {}
    t0 = time.time()
    for i, b in enumerate(bases):
        pa = os.path.join(PV, b + '.png')
        pb = os.path.join(PV, b + '_n.png')
        if not (os.path.isfile(pa) and os.path.isfile(pb)):
            continue
        try:
            A_rgb, A_a = prep(pa, meas)
            T_rgb, T_a = prep(pb, meas)
        except Exception:
            continue
        Ag = (A_rgb.mean(axis=2) / 255.0).astype(np.float64)
        Tm = (T_a >= 128).astype(np.float32)
        if Tm.sum() < 300:
            continue
        corr, dx, dy, sc = naive_ncc(Ag, T_rgb, Tm,
                                     [0.6, 0.7, 0.8, 0.9, 1.0, 1.1], step)
        if corr < -1:
            continue
        # 换算回原图坐标
        ia = Image.open(pa)
        s = meas / max(ia.size)
        res[b] = {
            'corr': round(corr, 4),
            'scale': sc,
            'dx': int(round(dx / s)),
            'dy': int(round(dy / s)),
            'src_size': list(ia.size),
            'n_size': list(Image.open(pb).size),
            'tier': ('A 同源' if corr > 0.85 else
                     'B 部分' if corr > 0.65 else 'C 不同'),
        }
        if (i + 1) % 20 == 0:
            print(f'  {i + 1}/{len(bases)}  {time.time() - t0:.0f}s', flush=True)
    io.open(out_path, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == '__main__':
    comp = json.load(io.open(os.path.join(ROOT, '.diag', 'n_composition.json'),
                             encoding='utf-8'))
    bases = [c['base'] for c in comp]
    n = 12 if '--sample' in sys.argv else len(bases)
    print(f'处理 {n} 对（全库 {len(bases)}）')
    out = os.path.join(ROOT, '.diag', 'n_samesource.json')
    res = run(bases[:n], out)
    from collections import Counter
    c = Counter(v['tier'] for v in res.values())
    print()
    print('=== 分级 ===')
    for k in ('A 同源', 'B 部分', 'C 不同'):
        print(f'  {k}: {c.get(k, 0)} ({c.get(k, 0) / max(1, len(res)) * 100:.1f}%)')
    print()
    for k, v in list(res.items())[:12]:
        print(f'  {k:22s} corr={v["corr"]:.4f} scale={v["scale"]:.2f} {v["tier"]}')
    print(f'\n[WRITE] {out}')