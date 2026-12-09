"""全量 SIFT：求所有 X/X_n 对的精确变换（scale/angle/tx/ty）。

## 已验证（8/8 成功）
SIFT 特征点匹配 + RANSAC：
  scale ≈ 1.0000、angle ≈ 0 ⇒ X 与 X_n 是**同一幅画、纯平移**
  inlier 比例 > 93% ⇒ 变换可靠
⇒ 用户「背景图绝对可以对齐原图」的判断正确。

## 输出
`n_align_sift_full.json`：每对
  {scale, angle, tx, ty, sx, sy, x_size, n_size, good, inliers, ok}
语义：X_n 原图坐标 = X 原图坐标 * scale + (tx, ty)
      （scale≈1，纯平移）

## 页面用法（X_n 贴到 X 上，人物对齐）
  X 显示缩放 kA、偏移 offA
  X_n 显示缩放 kB = kA / scale
  X_n 偏移 offB = offA - (tx, ty) * kB
"""
import io
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

from build_n_align_sift import align  # noqa: E402

import paths as P  # noqa: E402

ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')

# 所有有 _n 立绘的
bases = sorted(f[:-6] for f in os.listdir(PV)
               if f.endswith('_n.png') and not f.startswith('.')
               and os.path.isfile(os.path.join(PV, f[:-6] + '.png')))
print(f'全量 {len(bases)} 对')
out = {}
t0 = time.time()
for i, b in enumerate(bases):
    r = align(b)
    if r:
        out[b] = r
    if (i + 1) % 100 == 0:
        print(f'  {i + 1}/{len(bases)}  {time.time() - t0:.0f}s  '
              f'成功 {sum(1 for v in out.values() if v.get("ok"))}', flush=True)

ok = sum(1 for v in out.values() if v.get('ok'))
print()
print(f'处理 {len(out)}，成功 {ok} ({ok / max(1, len(out)) * 100:.1f}%)')
# scale / angle 分布
scales = [v.get('scaleXn2X', 0) for v in out.values() if v.get('ok')]
angles = [abs(v.get('angle', 0)) for v in out.values() if v.get('ok')]
if scales:
    import statistics as st
    print(f'  scale: 中位 {st.median(scales):.5f} '
          f'范围 {min(scales):.5f}~{max(scales):.5f}')
    print(f'  |angle|: 中位 {st.median(angles):.2f}° '
          f'最大 {max(angles):.2f}°')

p = os.path.join(ROOT, '.diag', 'n_align_sift_full.json')
io.open(p, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(out, ensure_ascii=False, indent=1))
print(f'[WRITE] {p}')