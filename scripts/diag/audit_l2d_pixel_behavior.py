"""
像素级行为审计：把参数设为不同档位，渲染出 PNG，逐像素对比「左侧 vs 右侧」变化量。

这是补上现有审计的最后一层：
  · 字段级审计（audit_l2d_truth_coverage.py）：字段有没有被读到      → 查不出行为
  · 顶点级探针（AlBehaviorProbe）：顶点/opacity 有没有变            → 查不出"看不看得见"
  · **像素级审计（本脚本）**：图变了没有、左右各自变了多少            → 唯一能回答"两只鞋"

用法（Unity 侧先跑出 PNG）：
  1. AlParamShot 组件对指定参数逐个取值渲染 PNG
  2. 本脚本读 PNG 对比
"""
import json
import os
import sys
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIR = os.path.join(ROOT, '.diag', 'unity_l2d', 'param_shots')


def load(name):
    p = os.path.join(DIR, name)
    return Image.open(p).convert('RGBA') if os.path.exists(p) else None


def diff_stats(a, b):
    """返回 (总变化像素数, 左侧变化数, 右侧变化数, 中部变化数)。"""
    if a is None or b is None:
        return None
    wa, ha = a.size
    pa, pb = a.load(), b.load()
    total = left = right = mid = 0
    half = wa // 2
    for y in range(0, ha, 2):           # 隔行采样，够用且快
        for x in range(0, wa, 2):
            r1, g1, b1, a1 = pa[x, y]
            r2, g2, b2, a2 = pb[x, y]
            d = abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2) + abs(a1 - a2)
            if d <= 12:
                continue
            total += 1
            if x < half - wa // 20:
                left += 1
            elif x > half + wa // 20:
                right += 1
            else:
                mid += 1
    return total, left, right, mid


def main():
    if not os.path.isdir(DIR):
        print('目录不存在:', DIR)
        return 1

    files = sorted(os.listdir(DIR))
    print('shots:', files)

    # 找同名参数的多个档位
    groups = {}
    for f in files:
        if not f.endswith('.png'):
            continue
        base = f[:-4]                       # Param_v0.00
        if '_v' not in base:
            continue
        pname, val = base.rsplit('_v', 1)
        groups.setdefault(pname, []).append((float(val), f))

    if not groups:
        print('没找到 <参数>_v<值>.png 命名的截图')
        return 1

    fails = []
    for pname, items in sorted(groups.items()):
        items.sort()
        print()
        print('=== %s ===' % pname)
        vals = [v for v, _ in items]
        print('  档位:', vals)
        imgs = {v: load(f) for v, f in items}
        if any(im is None for im in imgs.values()):
            print('  缺图，跳过')
            continue

        # 与默认档（中间那个）比
        defaultv = sorted(vals, key=lambda v: abs(v))[0]
        base = imgs[defaultv]
        for v in vals:
            if v == defaultv:
                continue
            st = diff_stats(base, imgs[v])
            if st is None:
                continue
            total, left, right, mid = st
            lr = 'balanced' if min(left, right) > max(left, right) * 0.5 else 'UNBALANCED'
            print('  %+.2f vs %+.2f: 总变化=%d 左=%d 右=%d 中=%d  [%s]' % (
                v, defaultv, total, left, right, mid, lr))
            if total > 200 and (left == 0 or right == 0):
                fails.append((pname, v, '只改了单侧'))
                print('    ✗ 只改了单侧（另一侧 0 变化）')
            elif total > 200 and lr == 'UNBALANCED':
                fails.append((pname, v, '两侧不平衡'))
                print('    ⚠ 两侧不平衡（可能只剩一只鞋）')

    print()
    print('=== 结论 ===')
    if fails:
        for f in fails:
            print('  ✗ %s @ %+.2f: %s' % f)
        return 1
    print('  全部参数在像素层两侧均衡')
    return 0


if __name__ == '__main__':
    sys.exit(main())
