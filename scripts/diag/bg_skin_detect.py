"""24 张背景图的人像判定：用「肤色像素占比」这个真正有区分力的特征。

## 为什么之前失败
`edge_ratio`（中心边缘密度）+ `std_ratio`（中心色彩方差）在已知样本上召回率仅 5%
—— 风景背景的中心复杂度同样很高，形态学特征区分不了「有没有人」。

## 本脚本换特征：肤色像素占比
ACG 立绘的角色皮肤是**高亮度低饱和的暖色**（R>G>B 且 R 明显高于 B）。
判据：
```
肤色像素 = R>95 且 G>40 且 B>20
           且 max(R,G,B)-min(R,G,B)>15
           且 |R-G|>15 且 R>G 且 R>B
肤色占比 = 肤色像素数 / 总像素数
```
先拿**已知标注**做阳性/阴性对照，确认这个特征有区分力再用于 24 张。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'Output', 'Raw')
CF = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')


def skin_ratio(path, max_side=480):
    """肤色像素占比。缩到 max_side 加速。"""
    im = Image.open(path).convert('RGB')
    w, h = im.size
    s = min(1.0, max_side / max(w, h))
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
    a = np.asarray(im).astype(np.int16)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mx = np.maximum(np.maximum(R, G), B)
    mn = np.minimum(np.minimum(R, G), B)
    mask = ((R > 95) & (G > 40) & (B > 20)
            & ((mx - mn) > 15)
            & (np.abs(R - G) > 15)
            & (R > G) & (R > B))
    return float(mask.mean())


def main():
    cf = json.load(io.open(CF, encoding='utf-8'))
    labels = cf.get('labels') or {}

    # ---- 阳性/阴性对照 ----
    import random
    random.seed(7)
    pos = [k for k, v in labels.items() if v == 1]
    neg = [k for k, v in labels.items() if v == 0]
    ps = random.sample(pos, 60)
    ns = random.sample(neg, 60)

    def measure(keys):
        out = []
        for k in keys:
            d, n = k.split('/')
            p = os.path.join(RAW, d, n + '.png')
            if not os.path.isfile(p):
                continue
            try:
                out.append(skin_ratio(p))
            except Exception:
                pass
        return out

    pr = measure(ps)
    nr = measure(ns)
    if pr and nr:
        print('=== 肤色占比对照（已知标注）===')
        print(f'  有角色 {len(pr)} 张: 中位 {np.median(pr):.4f} '
              f'p25={np.percentile(pr,25):.4f} p75={np.percentile(pr,75):.4f} '
              f'max={max(pr):.4f}')
        print(f'  无角色 {len(nr)} 张: 中位 {np.median(nr):.4f} '
              f'p25={np.percentile(nr,25):.4f} p75={np.percentile(nr,75):.4f} '
              f'max={max(nr):.4f}')

        # 扫阈值找最佳
        best = None
        for thr in (0.005, 0.01, 0.015, 0.02, 0.03, 0.05, 0.08, 0.10):
            tp = sum(1 for x in pr if x > thr)
            fp = sum(1 for x in nr if x > thr)
            rec = tp / max(1, len(pr))
            prec = tp / max(1, tp + fp)
            f1 = 2 * prec * rec / max(1e-9, prec + rec)
            print(f'    thr={thr:.3f}  召回={rec * 100:5.1f}%  精确={prec * 100:5.1f}%  F1={f1:.2f}')
            if best is None or f1 > best[0]:
                best = (f1, thr, rec, prec)
        print(f'  ⇒ 最佳 thr={best[1]:.3f}  F1={best[0]:.2f}  召回={best[2] * 100:.0f}%  精确={best[3] * 100:.0f}%')
        print()
        if best[2] < 0.5:
            print('  ❌ 召回率 < 50% ⇒ 这个特征也不行，24 张必须人工看')
            return
    else:
        best = (0, 0.02, 0, 0)

    # ---- 用于 24 张 ----
    targets = []
    for d in ('loadingbg', 'bg'):
        p = os.path.join(RAW, d)
        if not os.path.isdir(p):
            continue
        for f in sorted(os.listdir(p)):
            if not f.endswith('.png'):
                continue
            key = f'{d}/{f[:-4]}'
            if key in labels:
                continue
            if d == 'bg' and 'wuaihuilang' not in key:
                continue
            targets.append(key)

    print(f'=== 24 张判定（thr={best[1]:.3f}）===')
    thr = best[1]
    res = {}
    for k in targets:
        d, n = k.split('/')
        p = os.path.join(RAW, d, n + '.png')
        if not os.path.isfile(p):
            continue
        try:
            r = skin_ratio(p)
        except Exception:
            continue
        v = 1 if r > thr else 0
        res[k] = {'skin': round(r, 4), 'v': v}
        print(f'  {k:34s} 肤色={r:.4f}  → {"有角色" if v else "无角色"}')

    out = os.path.join(ROOT, '.diag', 'bg24_skin.json')
    io.open(out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print(f'\n[WRITE] {out}')


if __name__ == '__main__':
    main()