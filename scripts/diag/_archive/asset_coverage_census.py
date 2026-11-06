#!/usr/bin/env python3
"""全资产提取状态盘点：哪些源包已提、哪些还是空白。

用于决定「下一步做哪块」——不猜，按缺口量排序。

用法:
  py -3 scripts/diag/asset_coverage_census.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# 资产目录 → 预期产物目录
PAIRS = [
    ('painting', 'Paintings_v2'),
    ('paintingface', 'Paintingface'),
    ('spine', 'Spine_v2'),
    ('live2d', 'Live2D'),
    ('cue', 'Cue'),
    ('bg', 'Bg'),
    ('char', 'Char'),
    ('ui', 'UI'),
    ('dorm3d', 'Dorm3D'),
    ('island', 'Island'),
    ('item', 'Item'),
    ('equips', 'Equips'),
]


def count_files(p):
    if not os.path.isdir(p):
        return 0
    return len([f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f))])


def main():
    print('=' * 88)
    print('全资产提取状态盘点')
    print('=' * 88)
    print(f'{"源目录":<18}{"源文件":>9}{"产物目录":<20}{"产物":>9}  状态')
    print('-' * 88)

    rows = []
    for src_name, out_name in PAIRS:
        src = os.path.join(P.AB, src_name)
        out = os.path.join(P.OUT, out_name)
        s_n = count_files(src)
        o_n = count_files(out) if os.path.isdir(out) else 0
        # 产物是目录形态（每个模型一个子目录）时也算
        if os.path.isdir(out):
            sub = len([d for d in os.listdir(out) if os.path.isdir(os.path.join(out, d))])
            o_n = max(o_n, sub)
        status = '✅ 已提取' if o_n > 0 else ('⬜ 未提取' if s_n > 0 else '— 无源包')
        print(f'{src_name:<18}{s_n:>9}{out_name:<20}{o_n:>9}  {status}')
        rows.append((src_name, s_n, out_name, o_n, status))

    print('\n' + '=' * 88)
    print('【未提取的（按源包量排序）】')
    missing = sorted([r for r in rows if r[4] == '⬜ 未提取'], key=lambda t: -t[1])
    if not missing:
        print('  无')
    for src_name, s_n, out_name, o_n, _ in missing:
        print(f'  {src_name:<18} 源 {s_n} → 预期 {out_name}  （未提取）')

    print('\n【已提取的】')
    for r in rows:
        if r[4] == '✅ 已提取':
            print(f'  {r[0]:<18} 源 {r[1]:>6} → 产物 {r[2]} ({r[3]})')

    # 单独检查几个特殊产物
    print('\n' + '=' * 88)
    print('【特殊产物】')
    for name in ('paintingface_mapping.json', 'index.json', 'ship_l2d_map.json',
                 'l2d_runtime_meta.json', 'param_drawables.json', 'motion_curve_sets.json'):
        p = os.path.join(P.OUT, 'gallery_v2', name)
        if not os.path.isfile(p):
            p = os.path.join(P.OUT, name)
        ok = os.path.isfile(p)
        sz = os.path.getsize(p) / 1024 if ok else 0
        print(f'  {name:<28} {"✅ " + format(sz, ".0f") + " KB" if ok else "⬜ 缺"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
