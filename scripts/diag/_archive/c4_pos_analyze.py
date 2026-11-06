#!/usr/bin/env python3
"""分析 C4 阳性对照产物：Touch* 框的实际位置与尺寸。

用来回答：为什么「包围盒与画布求交」判据在 ougen_8 上永远为真？
判据三种可能：
  ① 框太大（覆盖整个画布）⇒ 永远相交
  ② 框在画布中心附近 ⇒ 动作甩不动它们
  ③ 动作根本没改这些 drawable 的顶点

用法:
  py -3 scripts/diag/c4_pos_analyze.py
"""
import os
import sys
import json
import argparse

sys.stdout.reconfigure(encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--path', default='.diag/c4_pos.json')
    a = ap.parse_args()
    p = a.path
    if not os.path.exists(p):
        print(f'✗ 不存在: {p}')
        return 2
    with open(p, encoding='utf-8') as f:
        d = json.load(f)

    b = d['baseline']
    W, H = b['W'], b['H']
    rows = b['rows']
    print(f'ship = {d["ship"]}')
    print(f'画布 W×H = {W:.0f} × {H:.0f}   x∈[-{W/2:.0f},{W/2:.0f}] y∈[-{H/2:.0f},{H/2:.0f}]')
    print(f'Touch* 共 {b["nAll"]} 个，静止态出画布 {b["nOut"]}')
    print()

    # 按面积降序
    rows_sorted = sorted(rows, key=lambda r: -(r['w'] * r['h']))
    print(f'{"id":<18} {"x0":>9} {"x1":>9} {"y0":>9} {"y1":>9} {"w":>9} {"h":>9} {"覆盖率":>8}')
    print('-' * 96)
    for r in rows_sorted:
        cov = (r['w'] * r['h']) / (W * H) * 100
        print(f'{r["id"]:<18} {r["x0"]:>9.1f} {r["x1"]:>9.1f} '
              f'{r["y0"]:>9.1f} {r["y1"]:>9.1f} {r["w"]:>9.1f} {r["h"]:>9.1f} {cov:>7.1f}%')

    print()
    small = [r for r in rows if r['w'] < 1 and r['h'] < 1]
    print(f'尺寸 <1 的标记件 = {len(small)}')
    for r in small:
        cx, cy = (r['x0'] + r['x1']) / 2, (r['y0'] + r['y1']) / 2
        print(f'  {r["id"]:<18} w={r["w"]:.3f} h={r["h"]:.3f} 中心=({cx:.1f},{cy:.1f})')

    # 结论判据
    print('\n=== 判据分析 ===')
    big = [r for r in rows if (r['w'] * r['h']) / (W * H) > 0.5]
    print(f'覆盖画布 >50% 的框: {len(big)} 个')
    if big:
        print('  ⇒ 框太大，动作移动几十像素也不会出画布 ⇒ 判据永远为真')

    # 各动作对框位置的实际影响：比较 baseline 与每个动作的 x0
    print('\n各动作对框中心的位移（取位移最大的 5 个区）:')
    for res in d.get('results') or []:
        print(f'  {res["group"]:<18} 出画布={res["n_out"]}')
    print('\n⚠️ 若所有动作的 n_out 都是 0，且框覆盖率 >50%，')
    print('   则「包围盒与画布求交」判据在本模型上**无区分力**，不能作为 C4 落地依据。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
