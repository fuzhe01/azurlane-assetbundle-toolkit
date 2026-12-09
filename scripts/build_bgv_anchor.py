"""更稳的对齐依据：不用 alpha bbox，用**贴片自身作为锚点**。

## 为什么不能用 alpha bbox（上一版的问题）
```
ougen_8 原图内容高 1545 = 满高 ⇒ 因为背景不透明，alpha bbox 就是整图
无背景版内容高 1482          ⇒ 背景被裁，bbox 是角色本体
⇒ 两者不可比
```

## 正确做法：**贴片就是天然锚点**
```
贴片 _face1.png 是「脸上的那块」，在原图和无背景版里都存在。
实测：ougen_8 在原图 ncc=0.9901、在无背景版全图最优 ncc=0.9901
⇒ 同一张脸在两图里都能被找到
⇒ 用「贴片在两图的尺寸比 = 尺度比」「贴片在两图的位置 = 基准点」
```

## 输出
`bgv_anchor.json`: { key: {a:[x,y,w,h,ncc], n:[x,y,w,h,ncc], scale, } }
页面用 anchor 把无背景版缩放/平移到与原图一致。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cv2
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'bgv_anchor.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))


def lc(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_COLOR)


def find_patch(base, tpl, scales=np.arange(0.75, 1.35, 0.025)):
    """多尺度找 tpl 在 base 里的最优位置。返回 (x,y,w,h,ncc)。"""
    H, W = base.shape[:2]
    best = None
    for sc in scales:
        tw = int(round(tpl.shape[1] * sc))
        th = int(round(tpl.shape[0] * sc))
        if tw < 10 or th < 10 or tw > W or th > H:
            continue
        t = cv2.resize(tpl, (tw, th), interpolation=cv2.INTER_AREA)
        try:
            res = cv2.matchTemplate(base, t, cv2.TM_CCOEFF_NORMED)
        except Exception:
            continue
        _, mv, _, (mx, my) = cv2.minMaxLoc(res)
        if best is None or mv > best[4]:
            best = (int(mx), int(my), tw, th, float(mv))
    return best


def main():
    args = sys.argv[1:]
    keys = [a for a in args if not a.startswith('--')]
    apply = '--apply' in args
    if not keys:
        keys = [k for k in slots
                if os.path.isfile(os.path.join(PV, k + '_n.png'))
                and os.path.isfile(os.path.join(PV, k + '_face1.png'))]
    print(f'待算: {len(keys)} 个')
    out = {}
    if os.path.isfile(OUT):
        try:
            out = json.load(io.open(OUT, encoding='utf-8'))
        except Exception:
            out = {}
    n_ok = n_skip = 0
    for i, k in enumerate(keys):
        rec = slots.get(k) or {}
        p = rec.get('slot_pct')
        a_p = os.path.join(PV, k + '.png')
        n_p = os.path.join(PV, k + '_n.png')
        f_p = os.path.join(PV, k + '_face1.png')
        if not p or not all(os.path.isfile(x) for x in (a_p, n_p, f_p)):
            n_skip += 1
            continue
        ma = lc(a_p)
        mn = lc(n_p)
        fi = lc(f_p)
        if ma is None or mn is None or fi is None:
            n_skip += 1
            continue
        # 原图：用槽位尺寸作为起始尺度（已知正确）
        Ho, Wo = ma.shape[:2]
        bw = max(8, int(round(Wo * p[2] / 100)))
        bh = max(8, int(round(Ho * p[3] / 100)))
        tpl_a = cv2.resize(fi, (bw, bh), interpolation=cv2.INTER_AREA)
        ra = find_patch(ma, tpl_a, scales=np.arange(0.97, 1.031, 0.01))
        rn = find_patch(mn, tpl_a, scales=np.arange(0.75, 1.35, 0.025))
        if not ra or not rn:
            n_skip += 1
            continue
        # 尺度比 = 无背景版里贴片尺寸 / 原图贴片尺寸
        scl = (rn[2] / float(ra[2]) + rn[3] / float(ra[3])) / 2.0
        out[k] = {
            'a': {'box': [ra[0], ra[1], ra[2], ra[3]], 'ncc': round(ra[4], 4),
                  'size': [Wo, Ho]},
            'n': {'box': [rn[0], rn[1], rn[2], rn[3]], 'ncc': round(rn[4], 4),
                  'size': [mn.shape[1], mn.shape[0]]},
            'scale': round(scl, 5),
        }
        n_ok += 1
        if n_ok <= 8:
            print(f'  {k:22s} 尺度比 {scl:.4f}  原图 ncc={ra[4]:.3f} 无背景 ncc={rn[4]:.3f}')
        if (i + 1) % 100 == 0:
            print(f'  ... {i+1}/{len(keys)}', flush=True)
    print(f'\n成功 {n_ok} / 跳过 {n_skip}')
    if apply:
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {OUT}  ({os.path.getsize(OUT)//1024} KB)')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
