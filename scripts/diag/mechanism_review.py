#!/usr/bin/env python3
"""全局机制复核：源表字段 → 导出字段的映射，以及**每个字段的真实消费情况**。

## 为什么不能只看字段名
`build_ship_l2d_map.py` 对字段做了**扁平化重命名**：
```
action_trigger.action      → at.action / action
action_trigger.num         → num
action_trigger.type        → type / at.type
action_trigger_active.enable → enable
action_trigger_active.ignore → ignore
draw_able_name             → draw
parameter                  → param
relation_parameter         → relation (map/xy/delayed)
```
⇒ 直接对比字段名会得出「源表有但导出没有」的假结论（上一版就这样）。

## 本脚本要回答
1. 每个源表字段**最终去了哪里**（导出字段 / 壳内保留 / 真丢弃）
2. 前端是否**真的读取**它（按关键字搜代码，跳过注释）
3. 标 DONE 的项，**依据是什么**（有实验/有真源，还是只"接了代码"）
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

# 源表字段 → (导出字段名, 前端读取关键字, 当前标级)
MAP = [
    ('id',                 '(壳内)',        None,            'N/A'),
    ('ship_skin_id',       '(壳内)',        None,            'N/A'),
    ('draw_able_name',     'draw',          'draw',          'DONE'),
    ('parameter',          'param',         'param',         'DONE'),
    ('mode',               'mode',          'mode',          'DONE'),
    ('range',              'range',         'range',         'DONE'),
    ('range_abs',          'range_abs',     'range_abs',     'DONE'),
    ('smooth',             'smooth',        'smooth',        'DONE'),
    ('start_value',        'start_value',   'start_value',   'PARTIAL'),
    ('save_parameter',     '(真丢弃)',      'save_parameter', 'PARTIAL'),
    ('revert',             'revert',        'revert',        'DONE'),
    ('revert_smooth',      'revert_smooth', 'revert_smooth', 'DONE'),
    ('revert_action_index','(真丢弃)',      'revert_action_index', 'MISSING'),
    ('revert_idle_index',  '(真丢弃)',      'revert_idle_index',   'MISSING'),
    ('limit_time',         'limit_time',    'limit_time',    'DONE'),
    ('ignore_action',      'ignore_action', 'ignore_action', 'PARTIAL'),
    ('ignore_react',       'ignore_react',  'ignore_react',  'DONE'),
    ('react_condition',    'react_condition', 'react_condition', 'DONE'),
    ('react_pos_x',        'react_pos_x',   'react_pos_x',   'DONE'),
    ('react_pos_y',        'react_pos_y',   'react_pos_y',   'DONE'),
    ('offset_x',           'offset_x',      'offset_x',      'DONE'),
    ('offset_y',           'offset_y',      'offset_y',      'DONE'),
    ('offset_circle',      '(真丢弃)',      'offset_circle', 'MISSING'),
    ('drag_direct',        'drag_direct',   'drag_direct',   'DONE'),
    ('relation_parameter', 'relation',      'relation',      'DONE'),
    ('parts_data',         'parts_data',    'parts_data',    'PARTIAL'),
    ('gyro',               '(真丢弃)',      'gyro',          'DONE'),
    ('gyro_x',             '(真丢弃)',      'gyro_x',        'DONE'),
    ('gyro_y',             '(真丢弃)',      'gyro_y',        'DONE'),
    ('gyro_z',             '(真丢弃)',      None,            'N/A'),
    ('listener_data',      '(真丢弃)',      'listener_data', 'MISSING'),
    ('shop_action',        '(真丢弃)',      'shop_action',   'MISSING'),
    ('action_trigger',     'at/type/action/...', 'action_trigger', 'PARTIAL'),
    ('action_trigger_active','enable/ignore','enable',       'PARTIAL'),
]


def count_reads(src, kw):
    """统计前端**代码**里出现次数（跳过纯注释行）。"""
    if not kw:
        return 0
    n = 0
    for line in src.split('\n'):
        s = line.strip()
        if s.startswith('/*') or s.startswith('*') or s.startswith('//'):
            continue
        if kw in line:
            n += 1
    return n


def main():
    src = open(HTML, encoding='utf-8').read()
    exp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                         encoding='utf-8'))
    exp_fields = set()
    for mk, rs in exp.items():
        for r in rs or []:
            if isinstance(r, dict):
                exp_fields.update(r.keys())

    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    rows = [v for v in raw.values() if isinstance(v, dict)]
    tot = len(rows)

    print('=' * 104)
    print('全局机制复核：源表字段 → 导出去向 → 前端读取 → 标级是否可信')
    print('=' * 104)
    print(f'\n{"源表字段":<24}{"非空":>9}{"导出去向":<20}{"前端读":>7}{"标级":<10}复核')
    print('-' * 104)

    issues = []
    for field, dest, kw, lv in MAP:
        nn = sum(1 for r in rows if r.get(field) not in (None, '', [], {}, 0))
        nread = count_reads(src, kw) if kw else 0
        if dest.startswith('('):
            # 未直接导出
            in_exp = dest == '(壳内)'
        else:
            parts = dest.split('/')
            in_exp = all(p in exp_fields for p in parts if p)
            if dest == 'relation':
                in_exp = 'relation' in exp_fields
        # 复核逻辑
        note = ''
        if lv == 'DONE' and not dest.startswith('(') and not in_exp:
            note = '⚠️ 标 DONE 但导出里没有'
            issues.append((field, note))
        elif lv == 'DONE' and nn > 500 and nread == 0:
            note = '⚠️ 标 DONE 但前端 0 次读取'
            issues.append((field, note))
        elif lv in ('MISSING', 'PARTIAL') and nread > 0:
            note = f'ℹ️ 标 {lv} 但前端有 {nread} 次读取'
        elif lv == 'DONE' and nread == 0 and not dest.startswith('('):
            note = 'ℹ️ 前端 0 次（可能由别的字段间接用）'
        print(f'{field:<24}{nn:>5} ({nn/tot*100:4.1f}%){dest:<20}{nread:>7}{lv:<10}{note}')

    print('\n' + '=' * 104)
    print('【需处置的问题】')
    print('=' * 104)
    if issues:
        for f, n in issues:
            print(f'  {f:<24}{n}')
    else:
        print('  无')

    # 额外：导出里从不被前端读取的字段
    print('\n【导出字段里前端 0 次读取的（可能是死数据）】')
    for f in sorted(exp_fields):
        if f in ('kind',):
            continue
        if count_reads(src, f) == 0:
            print(f'  {f}')


if __name__ == '__main__':
    sys.exit(main())
