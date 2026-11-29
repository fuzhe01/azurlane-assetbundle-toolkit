"""
Live2D 真源全机制审计（可复用，导入新模型前必跑）。

目的：不是按"遇到的问题"逐个查，而是**按真源全集枚举**所有机制，
对照 AlInteractive.cs 的消费点，输出"真源有、但我们没实现"的缺口。

用法：py -3 scripts/diag/audit_l2d_mechanisms.py [model_dir]
判据：每个非默认的字段/枚举值，若 C# 侧无对应消费 => 标 GAP
"""
import json
import os
import re
import sys
import collections

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SHIP_L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
CS = os.path.join(ROOT, '.diag', 'unity_l2d', 'Assets', 'Scripts', 'AlInteractive.cs')

src = json.load(open(SHIP_L2D, encoding='utf-8'))
cs = open(CS, encoding='utf-8').read()

print('=' * 80)
print('Live2D 真源全机制审计   总行数 %d' % len(src))
print('=' * 80)

# ── 1. action_trigger.type 分布（15 种已知） ──
TYPE_NAME = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}
tc = collections.Counter()
for v in src.values():
    at = v.get('action_trigger')
    if isinstance(at, dict) and 'type' in at:
        tc[at['type']] += 1
print()
print('=== 1. action_trigger.type 分布（15 种）===')
for t in sorted(TYPE_NAME):
    n = tc.get(t, 0)
    if n:
        print('  type %-2d %-26s %5d 行' % (t, TYPE_NAME[t], n))

# ── 2. listener_data.type 分布 ──
lc = collections.Counter()
for v in src.values():
    ld = v.get('listener_data')
    if isinstance(ld, dict) and ld.get('type') is not None:
        lc[ld['type']] += 1
print()
print('=== 2. listener_data.type 分布 ===')
LT = {1: 'ON_ACTION_PLAY(动作名触发)', 2: '区名触发(电视等)', 3: '未知/其它'}
for t in sorted(lc):
    print('  type %-2d %-24s %5d 行' % (t, LT.get(t, '?'), lc[t]))

# ── 3. listener change 的 op 值 ──
opc = collections.Counter()
for v in src.values():
    ld = v.get('listener_data')
    if isinstance(ld, dict):
        for ch in ld.get('change') or []:
            if isinstance(ch, list) and ch:
                opc[ch[0]] += 1
print()
print('=== 3. listener change[0] (op) 分布 ===')
for o, n in sorted(opc.items()):
    print('  op=%s  %5d 条' % (o, n))

# ── 4. 非默认字段分布（判定是否被 C# 消费） ──
def nondefault(field, default=(None, '', 0, '0', False, [], {})):
    n = 0
    for v in src.values():
        x = v.get(field)
        if x not in default:
            n += 1
    return n

print()
print('=== 4. 各字段非默认行数 + C# 消费点 ===')
CHECKS = [
    ('draw_able_name', '判定区'),
    ('parameter', '参数'),
    ('range', 'rangeMin'),
    ('range_abs', 'rangeAbs'),
    ('start_value', 'startValue'),
    ('mode', 'mode'),
    ('smooth', 'smooth'),
    ('revert', 'revert'),
    ('revert_smooth', 'revertSmooth'),
    ('revert_idle_index', 'revertIdleIndex'),
    ('revert_action_index', 'revertActionIndex'),
    ('limit_time', 'limitTime'),
    ('ignore_action', 'ignoreAction'),
    ('ignore_react', 'ignoreReact'),
    ('save_parameter', 'saveParameter'),
    ('drag_direct', 'dragDirect'),
    ('parts_data', 'parts'),
    ('relation_parameter', 'relationParameter'),
    ('react_condition', 'reactCondition'),
    ('react_pos_x', 'reactPosX'),
    ('react_pos_y', 'reactPosY'),
    ('gyro', 'gyro'),
    ('offset_x', 'offsetX'),
    ('offset_y', 'offsetY'),
    ('offset_circle', 'offsetCircle'),
    ('shop_action', 'shopAction'),
    ('listener_data', 'listener'),
]
gaps = []
for field, cskey in CHECKS:
    nd = nondefault(field)
    consumed = bool(re.search(r'\b' + re.escape(cskey) + r'\b', cs))
    mark = 'OK' if consumed else ('GAP' if nd > 0 else '—')
    if not consumed and nd > 0:
        gaps.append((field, nd))
    print('  %-20s 非默认%5d  C#.%-20s %s' % (field, nd, cskey, mark))

print()
print('=' * 80)
if gaps:
    print('【缺口】真源有值但 C# 未消费：')
    for f, n in gaps:
        print('  GAP  %-20s %d 行' % (f, n))
else:
    print('【无缺口】所有非默认字段都有 C# 消费点')
print('=' * 80)
sys.exit(1 if gaps else 0)
