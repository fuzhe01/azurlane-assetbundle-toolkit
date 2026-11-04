#!/usr/bin/env python3
"""建立完整的 Live2D 机制矩阵：34 个真源字段 × 前端实现状态 × 覆盖率。

## 为什么用矩阵而不是逐项修
用户明确要求：「单独改一项问题还是太容易引入新问题了」。

⇒ 先把**全局账**摆清楚：哪些机制已实现、哪些没实现、各自覆盖多少行。
   然后按「覆盖率高且未实现」优先，一次处理一批，避免逐项改动。

## 分级
| 级别 | 含义 |
|---|---|
| ✅ DONE | 前端已实现且已验收 |
| ⚠️ PARTIAL | 部分实现 / 有近似 |
| ❌ MISSING | 完全未实现 |
| — N/A | 无需实现（如 `id`、`ship_skin_id` 只是标识）|

## 判据
每个字段在前端 `gallery_src/index.html` 里被**读取**的次数（不是注释里提到）。
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

# (字段, 级别, 说明, 前端读取关键字)
MATRIX = [
    # ── 标识类（无需实现）──
    ('id', '— N/A', '条目主键（持久化键名用）', None),
    ('ship_skin_id', '— N/A', '皮肤标识', None),
    ('draw_able_name', '✅ DONE', '区名 → 命中/派发', 'draw'),
    ('parameter', '✅ DONE', '参数名 → 写入/读取', 'param'),
    # ── 参数写入语义 ──
    ('mode', '✅ DONE', 'Override/Additive/Multiply（每帧推进一律 Override，§228）', 'mode'),
    ('range', '✅ DONE', '参数值域夹紧', 'range'),
    ('range_abs', '✅ DONE', '绝对值域 vs 相对偏移', 'range_abs'),
    ('smooth', '✅ DONE', '参数过渡时长(ms)', 'smooth'),
    ('start_value', '⚠️ PARTIAL', '参数初值（真源非零仅 4/2505，未用于初始化）', 'start_value'),
    ('save_parameter', '⚠️ PARTIAL', '是否保存参数（5/2505 为 -1；当前按缺失=允许）', 'save_parameter'),
    ('revert', '✅ DONE', '松手回弹目标（-1=保持）', 'revert'),
    ('revert_smooth', '✅ DONE', '回弹时长', 'revert_smooth'),
    ('revert_action_index', '⚠️ EXPORTED_UNUSED', '**已导出**但前端 0 次读取（§238 复核修正）', 'revert_action_index'),
    ('revert_idle_index', '⚠️ EXPORTED_UNUSED', '**已导出**但前端 0 次读取（§238 复核修正）', 'revert_idle_index'),
    # ── 触发类型 ──
    ('action_trigger', '⚠️ PARTIAL', '16 种 type 的触发分派（1/9/10/11 已补，其余部分）', 'action_trigger'),
    ('action_trigger_active', '✅ DONE', 'enable 白名单 + ignore 黑名单双门控（§237 已实现+双向验收）', 'action_trigger_active'),
    ('limit_time', '✅ DONE', '冷却时长', 'limit_time'),
    ('ignore_action', '✅ DONE', '播动作期间不响应（§236 已实现+双向验收）', 'ignore_action'),
    ('ignore_react', '✅ DONE', '不触发反应', 'ignore_react'),
    ('react_condition', '✅ DONE', 'idle_on/idle_off 门控', 'react_condition'),
    ('react_pos_x', '✅ DONE', '反应位置 X', 'react_pos_x'),
    ('react_pos_y', '✅ DONE', '反应位置 Y', 'react_pos_y'),
    # ── 拖动/联动 ──
    ('offset_x', '✅ DONE', '拖动灵敏度 X', 'offset_x'),
    ('offset_y', '✅ DONE', '拖动灵敏度 Y', 'offset_y'),
    ('offset_circle', '❌ MISSING', '圆形拖拽（1/2505，不做）', 'offset_circle'),
    ('drag_direct', '✅ DONE', '拖动轴方向', 'drag_direct'),
    ('relation_parameter', '✅ DONE', '关联参数（drag_x/drag_y）', 'relation_parameter'),
    ('parts_data', '⚠️ PARTIAL', '部件档位推进（98 条）', 'parts_data'),
    # ── 听觉/物理 ──
    ('gyro', '✅ DONE', '陀螺仪（14 条，鼠标伪造）', 'gyro'),
    ('gyro_x', '✅ DONE', '陀螺仪轴 X', 'gyro_x'),
    ('gyro_y', '✅ DONE', '陀螺仪轴 Y', 'gyro_y'),
    ('gyro_z', '— N/A', '0 条', None),
    # ── 监听/其它 ──
    ('listener_data', '❌ MISSING', '监听器数据（60/2505，type+change+apply）', 'listener_data'),
    ('shop_action', '❌ MISSING', '商店预览行为（91 条，仅商店模式）', 'shop_action'),
]


def main():
    src = open(HTML, encoding='utf-8').read()
    lines = src.split('\n')

    print('=' * 100)
    print('Live2D 机制矩阵：34 个真源字段 × 前端实现 × 覆盖率')
    print('=' * 100)
    print(f'\n{"字段":<26}{"级别":<12}{"非空":>9}{"前端读取":>10}  说明')
    print('-' * 100)

    # 真源非空率
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                        encoding='utf-8'))
    rows = [v for v in raw.values() if isinstance(v, dict)]
    tot = len(rows)

    stat = collections.Counter()
    for field, level, note, kw in MATRIX:
        nn = 0
        if kw is not None or field in ('id', 'ship_skin_id', 'draw_able_name', 'parameter'):
            f2 = 'draw_able_name' if field == 'draw_able_name' else field
            nn = sum(1 for r in rows if r.get(f2) not in (None, '', [], {}, 0))
        # 前端读取计数（按关键字，只数代码行不含注释）
        nread = 0
        if kw:
            for l in lines:
                s = l.strip()
                if s.startswith('/*') or s.startswith('*') or s.startswith('//'):
                    continue
                if kw in l:
                    nread += 1
        stat[level] += 1
        pct = (nn / tot * 100) if tot else 0
        print(f'{field:<26}{level:<12}{nn:>5} ({pct:4.1f}%){nread:>10}  {note[:34]}')

    print('\n' + '=' * 100)
    print('【汇总】')
    print('=' * 100)
    for k in ('✅ DONE', '⚠️ PARTIAL', '❌ MISSING', '— N/A'):
        print(f'  {k:<14}{stat.get(k, 0)} 个字段')

    print('\n【❌ MISSING 的（按真源覆盖率排序，高价值优先）】')
    miss = [(f, n, note) for f, lv, note, _ in MATRIX if lv == '❌ MISSING'
            for n in [sum(1 for r in rows if r.get(f) not in (None, '', [], {}, 0))]]
    miss.sort(key=lambda x: -x[1])
    for f, n, note in miss:
        print(f'  {f:<24}{n:>5}/{tot}  {note}')

    print('\n【⚠️ PARTIAL 的（需评估是否补齐）】')
    part = [(f, n, note) for f, lv, note, _ in MATRIX if lv == '⚠️ PARTIAL'
            for n in [sum(1 for r in rows if r.get(f) not in (None, '', [], {}, 0))]]
    part.sort(key=lambda x: -x[1])
    for f, n, note in part:
        print(f'  {f:<24}{n:>5}/{tot}  {note}')


if __name__ == '__main__':
    sys.exit(main())
