#!/usr/bin/env python3
"""去钳位缺口的数据验证 v2（修正 segment 解析）。

motion3 Curve.Segments 格式（Cubism 规范）：
    [段数, 段1..., 段2..., ...]
  每段：
    op=0 Linear   → x, y            （2 个数）
    op=1 Bezier   → c1x,c1y,c2x,c2y,x,y  （6 个数）
    op=2 Stepped  → x, y            （2 个数）
    op=3 InverseStepped → x, y
  每段第一个数是 x（时间），后续才是值分量。

判据：y 值（段末的 y）超出 [min,max] 即为越界。
"""
import glob
import json
import os
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
SIREN_MODELS = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models')
L2D_OUT = os.path.join(ROOT, 'Output', 'Live2D')


def parse_segments(segs):
    """返回该曲线所有 y 值。"""
    if not segs:
        return []
    n = int(segs[0])
    i = 1
    ys = []
    for _ in range(n):
        if i >= len(segs):
            break
        op = int(segs[i]); i += 1
        if op == 0 or op == 2 or op == 3:      # Linear / Stepped / InverseStepped
            if i + 2 > len(segs): break
            i += 1                              # skip x
            ys.append(segs[i]); i += 1          # y
        elif op == 1:                            # Bezier
            if i + 6 > len(segs): break
            i += 1                              # skip c1x
            ys.append(segs[i]); i += 1          # c1y
            i += 1                              # skip c2x
            ys.append(segs[i]); i += 1          # c2y
            i += 1                              # skip x
            ys.append(segs[i]); i += 1          # y
        else:
            break
    return ys


ranges = {}
for f in glob.glob(os.path.join(SIREN_MODELS, '**', '*.defaults.json'), recursive=True):
    model = os.path.basename(f).replace('.defaults.json', '')
    ranges[model] = json.load(open(f, encoding='utf-8'))

TOL = 1e-4
total_curves = 0
violations = []
per_param = {}

for model, prm_range in ranges.items():
    mdir = os.path.join(L2D_OUT, model, 'motion')
    if not os.path.isdir(mdir):
        continue
    for f in glob.glob(os.path.join(mdir, '*.motion3.json')):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for c in d.get('Curves', []):
            if c.get('Target') != 'Parameter':
                continue
            pid = c.get('Id')
            r = prm_range.get(pid)
            if not r:
                continue
            lo, hi = r.get('min'), r.get('max')
            if lo is None or hi is None:
                continue
            total_curves += 1
            for v in parse_segments(c.get('Segments')):
                if v < lo - TOL or v > hi + TOL:
                    violations.append((model, pid, v, lo, hi, os.path.basename(f)))
                    per_param[pid] = per_param.get(pid, 0) + 1

print(f'检查曲线数: {total_curves}')
print(f'越界值数: {len(violations)}')
if violations:
    print('\n前 15 个越界样例:')
    for x in violations[:15]:
        print('  %s / %s = %.3f (量程 [%s, %s]) @ %s' % x)
    print('\n按参数聚合(前12):')
    for p, n in sorted(per_param.items(), key=lambda kv: -kv[1])[:12]:
        print('  %s: %d 次' % (p, n))
    print('\n结论: 存在真实越界值 ⇒ 去钳位是真缺口')
else:
    print('\n结论: 0 例 ⇒ 去钳位不适用')
sys.exit(0)
