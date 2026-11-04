#!/usr/bin/env python3
"""C4 修复前取证：ougen_8 的 44 个区里，画布内/画外 各自在 ship_l2d 有什么配置。

判据：如果画外那 33 个在真源里 `ignore_react=1` 或没有 action，说明它们**本来就不该可点**，
      与用户裁定一致。

用法:
  py -3 scripts/diag/c4_truth_by_bbox.py
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    with open(os.path.join(ROOT, '.diag', 'c4_ppu.json'), encoding='utf-8') as f:
        c4 = json.load(f)
    with open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8') as f:
        l2d = json.load(f)
    with open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json'), encoding='utf-8') as f:
        skin = json.load(f)

    sid = None
    for k, v in skin.items():
        if isinstance(v, dict) and v.get('painting') == 'ougen_8':
            sid = int(k)
            break
    rows = [v for v in l2d.values() if isinstance(v, dict) and v.get('ship_skin_id') == sid]
    by_draw = {}
    for r in rows:
        dn = (r.get('draw_able_name') or '').lower()
        if dn:
            by_draw[dn] = r

    inside = {r['id'].lower() for r in c4['rows'] if r['intersects']}
    outside = {r['id'].lower() for r in c4['rows'] if not r['intersects']}

    print('=' * 88)
    print(f'ougen_8 (skin_id={sid}) —— 画布内外 vs 真源配置')
    print('=' * 88)
    print(f'ship_l2d 行数 {len(rows)}，draw_able_name 索引 {len(by_draw)} 条')
    print(f'画布内 {len(inside)} / 画布外 {len(outside)}')

    for label, names in (('画布内（应可点）', inside), ('画布外（应不可点）', outside)):
        print(f'\n=== {label} ===')
        hdr = f'{"区名":<18}{"有真源":>7}{"ignore_react":>14}{"ignore_action":>14}{"有action":>9}'
        print(hdr)
        stats = {'有真源': 0, 'ignore_react=1': 0, '无action': 0}
        for n in sorted(names):
            r = by_draw.get(n)
            if not r:
                print(f'{n:<18}{"否":>7}{"-":>14}{"-":>14}{"-":>9}')
                continue
            stats['有真源'] += 1
            ir = r.get('ignore_react')
            ia = r.get('ignore_action')
            at = r.get('action_trigger')
            has_act = isinstance(at, dict) and bool(at.get('action'))
            if ir == 1:
                stats['ignore_react=1'] += 1
            if not has_act:
                stats['无action'] += 1
            print(f'{n:<18}{"是":>7}{str(ir):>14}{str(ia):>14}{str(has_act):>9}')
        print(f'  ⇒ {stats}')

    print('\n' + '=' * 88)
    print('【判据】')
    print('  若画布外那批多数 ignore_react=1 或无 action ⇒ 真源也认为它们不该响应')
    print('  ⇒ 与用户裁定「不在画面中绝对不可点」完全一致')


if __name__ == '__main__':
    main()
