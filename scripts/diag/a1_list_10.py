#!/usr/bin/env python3
"""列出 ougen_8 静止态 vis=true 的 10 个区，逐一带位置/尺寸/对应动作组。

用途：让用户判断「这 10 个是不是游戏里静止态该可点的全部」。

数据源：.diag/a1_xv_ougen_8.json（静置态快照，非新探针）。

## 为什么要逐个列
「44→10」只有数字没有内容，无法判断对不对。
必须给出：每个区的名字、画布位置、面积、以及它有没有同名动作组。
「有同名动作组」意味着它能被点击触发交互，「没有」则只是标记件。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
XV = os.path.join(ROOT, '.diag', 'a1_xv_ougen_8.json')
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8')


def main():
    if not os.path.isfile(XV):
        print('✗ 缺 .diag/a1_xv_ougen_8.json')
        return 2
    d = json.load(open(XV, encoding='utf-8'))
    rows = d['rows']

    # 动作组清单
    groups = set()
    md = os.path.join(L2D, 'motion')
    if os.path.isdir(md):
        for f in os.listdir(md):
            if f.endswith('.motion3.json'):
                groups.add(f[:-len('.motion3.json')])

    def group_of(tid):
        """TouchDrag11 → touch_drag11 ; TouchHead → touch_head"""
        import re
        n = tid.lower()
        n2 = re.sub(r'^touch', 'touch_', n)
        cands = [n2, n]
        for c in cands:
            if c in groups:
                return c
        return None

    vis_true = [r for r in rows if r['vis'] is True]
    vis_false = [r for r in rows if r['vis'] is False]

    print('=' * 96)
    print('ougen_8 静止态 vis=true 的区（这些是「加 vis 判据后仍可点」的全部）')
    print('=' * 96)
    print(f'\n共 {len(vis_true)} 个（total Touch* {len(rows)}）\n')

    print(f'{"#":>3} {"区名":<16}{"尺寸":>13}{"画布内":>8}{"位置(中心)":>20}{"动作组":<18}')
    print('-' * 96)
    for i, r in enumerate(sorted(vis_true, key=lambda x: str(x['id'])), 1):
        cy = (r['y0'] + r['y1']) / 2 if r['y0'] is not None else None
        cx = (r['x0'] + r['x1']) / 2 if r['x0'] is not None else None
        pos = f'({cx:.1f},{cy:.1f})' if cx is not None else 'n/a'
        size = f'{r["w"]:.2f}x{r["h"]:.2f}' if r['w'] is not None else 'n/a'
        g = group_of(r['id'])
        print(f'{i:>3} {r["id"]:<16}{size:>13}{str(r["inCanvas"]):>8}{pos:>20}{g or "(无)":<18}')

    # ---------- 关键分类 ----------
    print('\n' + '=' * 96)
    print('分类：这 10 个里，哪些是「能触发动作的真交互点」，哪些是标记')
    print('=' * 96)
    with_grp = [r for r in vis_true if group_of(r['id'])]
    no_grp = [r for r in vis_true if not group_of(r['id'])]
    print(f'\n  有同名动作组（可触发交互）: {len(with_grp)} 个')
    for r in with_grp:
        print(f'    {r["id"]:<16} → {group_of(r["id"])}')
    print(f'\n  无同名动作组（纯标记）: {len(no_grp)} 个')
    for r in no_grp:
        print(f'    {r["id"]:<16} 尺寸 {r["w"]:.2f}x{r["h"]:.2f}')

    # ---------- 被挡掉的 34 个 ----------
    print('\n' + '=' * 96)
    print('若加 vis 判据，会被挡掉的 34 个（用户可能「突然点不到」的地方）')
    print('=' * 96)
    blocked_with_grp = [r for r in vis_false if group_of(r['id'])]
    print(f'\n  其中有同名动作组的（这些原本能点出动作！）: {len(blocked_with_grp)} 个')
    for r in sorted(blocked_with_grp, key=lambda x: str(x['id'])):
        cy = (r['y0'] + r['y1']) / 2 if r['y0'] is not None else None
        cx = (r['x0'] + r['x1']) / 2 if r['x0'] is not None else None
        pos = f'({cx:.1f},{cy:.1f})' if cx is not None else 'n/a'
        inside = '画布内' if r['inCanvas'] else '画布外'
        print(f'    {r["id"]:<16} → {group_of(r["id"]):<16} {inside:<8} 中心{pos}')

    # ---------- 汇总 ----------
    print('\n' + '=' * 96)
    print('【结论】')
    print('=' * 96)
    n_canvas_in = sum(1 for r in vis_true if r['inCanvas'])
    print(f'  vis=true {len(vis_true)} 个，其中在画布内 {n_canvas_in} 个')
    print(f'  加 vis 判据后：')
    print(f'    可点区 44 → {len(vis_true)}')
    print(f'    其中**能触发动作的** {len(with_grp)} 个')
    print(f'    **会被挡掉的、原本能触发动作的** {len(blocked_with_grp)} 个  ← ★ 这是用户会感知到的损失')
    print()
    print('  ⇒ 关键判断点：')
    print(f'     被挡掉的 {len(blocked_with_grp)} 个区，在游戏里静止态到底能不能点？')
    print('     若能点 ⇒ 加 vis 判据会破坏功能')
    print('     若不能点 ⇒ 加 vis 判据是正确收敛')
    print()
    print('  ⚠️ 但注意：这些区 vis=false 只是**静止态**的取值。')
    print('     播对应动作时它们会变 true（§221 实测 idle3 时有 11 个从 false 变 true）。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
