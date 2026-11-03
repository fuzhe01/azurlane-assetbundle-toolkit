#!/usr/bin/env python3
"""Live2D 还原完整性审计：真源字段 → 产物 → 前端消费 三层对照（只读）。

目的：回答「有了全部游戏数据，还缺什么才能完美还原」。

三层：
  L1 真源层  inputs/azdata/ship_l2d.json 的 35 个字段，逐字段统计非默认行数
  L2 产物层  Output/gallery_v2/ship_l2d_map.json / anim_state.json 是否承载
  L3 消费层  gallery_src/index.html 是否读取该字段

判据：字段在 L1 有非默认数据、但 L2 或 L3 缺失 ⇒ 记为缺口。
退出码：0 = 无缺口；1 = 有缺口（只报告，不改任何文件）。
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, 'inputs', 'azdata')
GAL = os.path.join(ROOT, 'Output', 'gallery_v2')
FRONT = os.path.join(ROOT, 'gallery_src', 'index.html')

# 真源 35 字段（ship_l2d.json 顶层）
FIELDS = [
    'id', 'ship_skin_id', 'mode', 'draw_able_name', 'parameter', 'range',
    'range_abs', 'start_value', 'smooth', 'revert', 'revert_smooth',
    'revert_idle_index', 'revert_action_index', 'ignore_action', 'ignore_react',
    'limit_time', 'drag_direct', 'offset_x', 'offset_y', 'offset_circle',
    'action_trigger', 'action_trigger_active', 'listener_data',
    'relation_parameter', 'react_condition', 'react_pos_x', 'react_pos_y',
    'parts_data', 'save_parameter', 'gyro', 'gyro_x', 'gyro_y', 'gyro_z',
    'shop_action', 'ignore_react',
]

# 视为「无此设置」的默认值
DEFAULTS = {'', '0', '{}', '[]', 'empty', None}


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _nondefault(val):
    if val is None:
        return False
    if isinstance(val, str):
        return val.strip() not in DEFAULTS
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return True


def layer1_source():
    """真源层：逐字段统计非默认行数 + 样本值。"""
    data = _load(os.path.join(AZ, 'ship_l2d.json'))
    rows = [v for v in data.values() if isinstance(v, dict)]
    stat = {}
    for f in dict.fromkeys(FIELDS):
        n = 0
        kinds = Counter()
        sample = None
        for r in rows:
            v = r.get(f)
            if not _nondefault(v):
                continue
            n += 1
            s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
            kinds[s[:48]] += 1
            if sample is None:
                sample = s[:160]
        stat[f] = {'nondefault': n, 'distinct': len(kinds),
                   'top': kinds.most_common(3), 'sample': sample}
    return rows, stat


def layer2_artifacts():
    """产物层：ship_l2d_map.json 里出现的键集合。"""
    keys = Counter()
    path = os.path.join(GAL, 'ship_l2d_map.json')
    if not os.path.exists(path):
        return None, keys
    d = _load(path)
    for rows in d.values():
        for e in rows:
            for k in e:
                keys[k] += 1
    return d, keys


def layer3_frontend():
    """消费层：前端源码里出现的标识符。"""
    if not os.path.exists(FRONT):
        return '', ''
    with open(FRONT, encoding='utf-8', errors='replace') as f:
        src = f.read()
    return src, src.lower()


# 字段 → 前端可能的读法（别名）
FRONT_ALIASES = {
    'action_trigger': ['at.', 'actiontrigger', 'action_trigger'],
    'action_trigger_active': ['action_trigger_active', 'ata', 'fallback_idle'],
    'listener_data': ['listener', 'state_sets', 'statasets'],
    'relation_parameter': ['relation'],
    'react_condition': ['react'],
    'react_pos_x': ['react_pos', 'reactpos'],
    'react_pos_y': ['react_pos', 'reactpos'],
    'smooth': ['smooth'],
    'revert_smooth': ['revert_smooth', 'revertsmooth'],
    'ignore_action': ['ignore_action'],
    'ignore_react': ['ignore_react'],
    'limit_time': ['limit_time'],
    'start_value': ['start_value'],
    'mode': ['mode'],
    'drag_direct': ['drag_direct', 'dragdirect'],
    'offset_x': ['offset_x', 'offsetx'],
    'offset_y': ['offset_y', 'offsety'],
    'parts_data': ['parts_data', 'partsdata', 'parts'],
    'save_parameter': ['save_parameter'],
    'gyro': ['gyro'],
    'shop_action': ['shop_action'],
    'range_abs': ['range_abs'],
    'offset_circle': ['offset_circle'],
    'range': ['range'],
    'parameter': ['param'],
    'draw_able_name': ['draw'],
}


def main():
    print('=' * 78)
    print('Live2D 还原完整性审计（只读）')
    print('=' * 78)

    rows, stat = layer1_source()
    print(f'\n[L1] 真源 inputs/azdata/ship_l2d.json — {len(rows)} 行有效记录\n')
    print(f'  {"字段":<24}{"非默认行":>10}{"取值种数":>10}   样本')
    print('  ' + '-' * 74)
    for f, s in stat.items():
        flag = '' if s['nondefault'] else '  ← 全库无数据'
        print(f'  {f:<24}{s["nondefault"]:>10}{s["distinct"]:>10}   '
              f'{(s["sample"] or "-")[:34]}{flag}')

    mapdata, keys = layer2_artifacts()
    print('\n[L2] 产物 Output/gallery_v2/ship_l2d_map.json')
    if mapdata is None:
        print('  !! 文件不存在')
    else:
        print(f'  模型 {len(mapdata)} 个 / 条目 {sum(len(v) for v in mapdata.values())} 条')
        print('  条目键（出现次数）:')
        for k, n in keys.most_common(40):
            print(f'    {k:<20}{n}')

    src, low = layer3_frontend()
    print(f'\n[L3] 前端 gallery_src/index.html（{len(src)} 字符）')

    print('\n' + '=' * 78)
    print('缺口判定')
    print('=' * 78)
    gaps = []
    for f, s in stat.items():
        if s['nondefault'] == 0:
            continue
        aliases = FRONT_ALIASES.get(f, [f])
        in_front = any(a.lower() in low for a in aliases)
        in_map = f in keys or any(a in keys for a in aliases)
        if not in_map and not in_front:
            gaps.append((f, s['nondefault'], 'L2+L3 均无', s['sample']))
        elif not in_map:
            gaps.append((f, s['nondefault'], 'L2 无', s['sample']))
        elif not in_front:
            gaps.append((f, s['nondefault'], 'L3 未消费', s['sample']))

    if not gaps:
        print('  ✅ 无缺口')
    else:
        print(f'  ⚠️ {len(gaps)} 个字段有真源数据但未完整落地：\n')
        print(f'  {"字段":<22}{"真源行数":>9}  {"缺口位置":<12} 样本')
        print('  ' + '-' * 76)
        for f, n, where, sample in sorted(gaps, key=lambda x: -x[1]):
            print(f'  {f:<22}{n:>9}  {where:<12} {(sample or "-")[:30]}')
    print()
    return 1 if gaps else 0


if __name__ == '__main__':
    sys.exit(main())
