"""查 X 与 X_n 的尺寸关系：有无可推导的规律，供「丝滑切换」用。

## 已知
- `_n` 是**独立 bundle**（源包 `painting/X_n` 单独存在），不是从 X 抽离
- 尺寸不同：feiteliekaer_3 6296x3750 vs _n 3344x3078

## 要回答
1. 全库有多少对 X / X_n？尺寸差异是普遍还是个例？
2. 画布比例（宽高比）是否一致？（若一致，用 contain 缩放即可丝滑）
3. 人物在画布里的相对位置/占幅是否一致？（若一致，说明只是裁掉了背景）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image
import numpy as np

ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')

paint = {}
for f in os.listdir(PV):
    if f.endswith('.png') and not re.search(r'_face\d+$', f[:-4]):
        paint[f[:-4]] = os.path.join(PV, f)

pairs = []
for k in paint:
    if k.endswith('_n'):
        base = k[:-2]
        if base in paint:
            pairs.append((base, k))

print(f'盘上主立绘 {len(paint)}，X/_n 配对 {len(pairs)}')
print()

rows = []
for a, b in pairs:
    try:
        ia = Image.open(paint[a])
        ib = Image.open(paint[b])
    except Exception:
        continue
    wa, ha = ia.size
    wb, hb = ib.size
    ra, rb = wa / ha, wb / hb
    rows.append({
        'base': a, 'a': (wa, ha), 'b': (wb, hb),
        'ar_a': ra, 'ar_b': rb,
        'ar_diff': abs(ra - rb) / max(ra, rb),
        'w_ratio': wb / wa, 'h_ratio': hb / ha,
        'same_size': (wa, ha) == (wb, hb),
    })

print(f'=== 全库 {len(rows)} 对统计 ===')
same = sum(1 for r in rows if r['same_size'])
print(f'  尺寸完全相同: {same} / {len(rows)}')
ar_ok = sum(1 for r in rows if r['ar_diff'] < 0.01)
print(f'  宽高比差 < 1%: {ar_ok} / {len(rows)}')
ar_5 = sum(1 for r in rows if r['ar_diff'] < 0.05)
print(f'  宽高比差 < 5%: {ar_5} / {len(rows)}')

import statistics as st
if rows:
    print(f'  宽高比差 中位: {st.median([r["ar_diff"] for r in rows]) * 100:.2f}%')
    print(f'  w_ratio 范围: {min(r["w_ratio"] for r in rows):.3f} ~ {max(r["w_ratio"] for r in rows):.3f}')
    print(f'  h_ratio 范围: {min(r["h_ratio"] for r in rows):.3f} ~ {max(r["h_ratio"] for r in rows):.3f}')

print()
print(f'{"base":26s} {"原图":14s} {"无背景":14s} {"宽高比差":>8s} {"w比":>6s} {"h比":>6s}')
print('-' * 82)
for r in sorted(rows, key=lambda x: -x['ar_diff'])[:20]:
    print(f'{r["base"]:26s} {"%dx%d" % r["a"]:14s} {"%dx%d" % r["b"]:14s} '
          f'{r["ar_diff"] * 100:7.2f}% {r["w_ratio"]:6.3f} {r["h_ratio"]:6.3f}')

out = os.path.join(ROOT, '.diag', 'n_pairs.json')
io.open(out, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(rows, ensure_ascii=False, indent=1))
print(f'\n[WRITE] {out}（{len(rows)} 对）')