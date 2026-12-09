"""直接在无背景版上测贴片位置（不靠 align 推算）。

## 为什么必须这样
```
实测（probe_seam_score.py）：
  ougen_8: ③ align换算 = 18.225 == ① 原图 18.225  ✅ 对齐完美
  2b     : ③ align换算 = 30.757 >> ① 原图 16.323  ❌ 内容不匹配
          且 ④ 最优 = 30.757 与 ③ 完全相等 ⇒ 已是该图下最优，无法再改进
  2b 原图 4223x3754（宽高比 1.12）
  2b 无背景 3897x2082（宽高比 1.87）  ← 大片背景被裁，非线性变化
⇒ align 只有 scale≈1 + 平移，无法描述「裁掉背景」
⇒ 对这类图，正确做法是**直接在无背景版上重新定位**
```

## 实现
对每个 `_n`：用 `_face1.png` 在 `_n.png` 上做全图多尺度模板匹配，
取 NCC>0.8 的最优位置，直接写成 `_n` 自己的 `slot_pct`。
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
OUT = os.path.join(PV, 'face_slots_n.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))


def lg(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_GRAYSCALE)


def locate_in_n(key, rec, verbose=False):
    """在 _n.png 上定位 _face1.png。返回 {slot_pct, ncc, scale} 或 None。"""
    n_p = os.path.join(PV, key + '_n.png')
    f_p = os.path.join(PV, key + '_face1.png')
    if not (os.path.isfile(n_p) and os.path.isfile(f_p)):
        return None
    mn = lg(n_p)
    fi = lg(f_p)
    if mn is None or fi is None:
        return None
    Hn, Wn = mn.shape
    p = rec['slot_pct']
    # 期望尺寸：按原图槽位比例 × _n 尺寸（初值），后续多尺度搜索
    base_w = Wn * p[2] / 100.0
    base_h = Hn * p[3] / 100.0
    if base_w < 8 or base_h < 8:
        return None
    best = None
    # 多尺度：0.7 ~ 1.4
    for sc in np.arange(0.70, 1.45, 0.05):
        tw = int(round(base_w * sc))
        th = int(round(base_h * sc))
        if tw < 8 or th < 8 or tw > Wn or th > Hn:
            continue
        tpl = cv2.resize(fi, (tw, th), interpolation=cv2.INTER_AREA)
        try:
            res = cv2.matchTemplate(mn, tpl, cv2.TM_CCOEFF_NORMED)
        except Exception:
            continue
        _, mv, _, (mx, my) = cv2.minMaxLoc(res)
        if best is None or mv > best['ncc']:
            best = {'x': int(mx), 'y': int(my), 'w': tw, 'h': th,
                    'ncc': float(mv), 'scale': float(sc)}
    if best is None:
        return None
    b = best
    return {
        'out': [Wn, Hn],
        'slot_pct': [round(b['x'] / Wn * 100, 4), round(b['y'] / Hn * 100, 4),
                     round(b['w'] / Wn * 100, 4), round(b['h'] / Hn * 100, 4)],
        'slot_px': [b['x'], b['y'], b['w'], b['h']],
        'ncc': round(b['ncc'], 4),
        'scale': round(b['scale'], 3),
        'src': 'measured_in_n',
    }


def main():
    args = sys.argv[1:]
    keys = [a for a in args if not a.startswith('--')]
    apply = '--apply' in args
    if not keys:
        keys = [k for k in slots
                if os.path.isfile(os.path.join(PV, k + '_n.png'))
                and os.path.isfile(os.path.join(PV, k + '_face1.png'))]
    print(f'待测: {len(keys)} 个')
    out = {}
    if os.path.isfile(OUT):
        try:
            out = json.load(io.open(OUT, encoding='utf-8'))
        except Exception:
            out = {}
    n_new = n_fail = 0
    for i, k in enumerate(keys):
        rec = slots.get(k) or {}
        if 'slot_pct' not in rec:
            continue
        r = locate_in_n(k, rec)
        if r:
            out[k] = r
            n_new += 1
            if n_new <= 8:
                print(f"  {k:22s} ncc={r['ncc']:.3f} scale={r['scale']:.2f} "
                      f"px={r['slot_px']}")
        else:
            n_fail += 1
        if (i + 1) % 100 == 0:
            print(f'  ... {i+1}/{len(keys)}', flush=True)
    print(f'\n成功 {n_new} / 失败 {n_fail}')
    if apply:
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {OUT}')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
