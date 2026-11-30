"""真源字段消费审计（静态）：ship_l2d.json 的每个字段是否被导出层 + 消费层接住。

判据：字段在真源里出现过 → 导出层有 → Unity 侧 C# 有读取点。
任一层缺失 = 该字段的行为永远不可能正确（静默失效）。

═══════════════════════════════════════════════════════════════════
⚠️ 能力边界（2026-11-20 事故后补写，必须读）

能查：「字段有没有被读到」
**查不到**：「字段被读到了，但语义理解错了」

真实事故：`ignore_action` 被 C# 读到（审计全程绿），但语义被理解反了
（真源 live2ddrag.lua:236-238 = 「动作播放中不响应」，我一度实现成
「不再拦截」→ 后又改成「任何状态都拦」）⇒ 41 个判定区全部失效。

⇒ 审计绿 ≠ 行为对。语义必须另设闸门：

  ① 语义必须有**真源原文出处**（如 live2ddrag.lua:236-238），
     不能凭字段名或数值分布推断。本项目 docs/D1-D5_可执行判据.md
     已记录过 ignore_action 正确语义，本次仍改反 ⇒ 「写代码前先查文档」
     必须是固定动作。
  ② 每个「拦截型」字段（会让点击失效的）必须有**阴性对照**：
     构造一个应放行的状态（如已回 idle），断言它确实放行。
     只验「该拦的拦住了」而不验「该放的放行了」⇒ 永久锁死。
  ③ 拦截逻辑一律带**自愈上界**（超时/状态兜底），
     不允许出现「一旦进入就再也不恢复」的分支。
═══════════════════════════════════════════════════════════════════
"""
import json
import os
import sys
import re
import collections

ROOT = os.path.abspath('.')
SHIP_L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
EXPORT_PY = os.path.join(ROOT, '.diag', 'export_l2d_settings.py')
CONSUMER_CS = os.path.join(ROOT, '.diag', 'unity_l2d', 'Assets', 'Scripts', 'AlInteractive.cs')

src = json.load(open(SHIP_L2D, encoding='utf-8'))
print('ship_l2d.json 记录数:', len(src))

# 1) 字段使用频率 + 非默认值频率
field_total = collections.Counter()
field_nondefault = collections.Counter()
for v in src.values():
    for k, val in v.items():
        field_total[k] += 1
        # 非空/非0/非默认视为"有意义"
        if val in ('', None, 0, [], {}, '0'):
            continue
        if isinstance(val, list) and val == [0, 1]:
            continue
        field_nondefault[k] += 1

# 2) 导出脚本是否提到该字段（读 ship_l2d 的键名）
exp_src = open(EXPORT_PY, encoding='utf-8').read()

# 3) 消费层（C#）字段名（导出 JSON 的 camelCase 键 + 语义读取）
cs_src = open(CONSUMER_CS, encoding='utf-8').read()

# 真源字段 → 导出 JSON 键 的映射（人工声明，审计用）
MAP = {
    'draw_able_name': ['drawable'],
    'action_trigger': ['action', 'type', 'circle', 'hasTarget', 'target'],
    'action_trigger_active': ['revertIdle', 'enable', 'ignore'],
    'parameter': ['parameter'],
    'range': ['rangeMin', 'rangeMax'],
    'start_value': ['startValue'],
    'offset_x': ['offsetX'],
    'offset_y': ['offsetY'],
    'listener_data': ['listener'],
    'parts_data': ['parts'],
    'mode': ['mode'],
    'drag_direct': ['dragDirect'],
    'revert': ['revert'],
    'revert_smooth': ['revertSmooth'],
    'smooth': ['smooth'],
    'ignore_action': ['ignoreAction'],
    'ignore_react': ['ignoreReact'],
    'limit_time': ['limitTime'],
    'save_parameter': ['saveParameter'],
    'range_abs': ['rangeAbs'],
    'offset_circle': ['offsetCircle'],
    'relation_parameter': ['relationParameter'],
    'react_condition': ['reactCondition'],
    'react_pos_x': ['reactPosX'],
    'react_pos_y': ['reactPosY'],
    'gyro': ['gyro'],
    'gyro_x': ['gyroX'],
    'gyro_y': ['gyroY'],
    'gyro_z': ['gyroZ'],
    'revert_idle_index': ['revertIdleIndex'],
    'revert_action_index': ['revertActionIndex'],
    'shop_action': ['shopAction'],
}

rows = []
# 筛选键/纯元数据：导出脚本用它选记录，不需要 C# 逐条消费
SELECTOR_KEYS = {'ship_skin_id', 'id'}
print()
print('%-22s %7s %9s %7s %8s %s' % ('真源字段', '出现', '非默认', '导出层', '消费层', '状态'))
print('-' * 92)
issues = []
for f, total in field_total.most_common():
    nd = field_nondefault.get(f, 0)
    keys = MAP.get(f, [f])
    in_export = any(k in exp_src for k in keys) or f in exp_src
    in_cs = any(re.search(r'\b' + re.escape(k) + r'\b', cs_src) for k in keys)
    if f in SELECTOR_KEYS:
        status = '—(筛选键)'
    elif nd == 0:
        status = '—(全默认)'
    elif in_export and in_cs:
        status = 'OK'
    elif in_export and not in_cs:
        status = '✗ 未消费'
        issues.append((f, '导出有但 C# 没读'))
    elif not in_export:
        status = '✗ 未导出'
        issues.append((f, '导出脚本没写这个字段'))
    rows.append((f, total, nd, 'Y' if in_export else 'N', 'Y' if in_cs else 'N', status))
    print('%-22s %7d %9d %7s %8s %s' % (f, total, nd, 'Y' if in_export else 'N', 'Y' if in_cs else 'N', status))

print()
print('=== 缺口汇总（按影响分级）===')
if not issues:
    print('无缺口')
else:
    HIGH = 400    # 非默认行数 >= 400 视为高影响
    hi = [(f, why) for f, why in issues if field_nondefault.get(f, 0) >= HIGH]
    lo = [(f, why) for f, why in issues if field_nondefault.get(f, 0) < HIGH]
    print('[高影响 ≥%d 行] %d 项' % (HIGH, len(hi)))
    for f, why in hi:
        print('  %-22s %s  (非默认=%d)' % (f, why, field_nondefault.get(f, 0)))
    print('[低影响 <%d 行] %d 项（特殊玩法/遥测，暂缓）' % (HIGH, len(lo)))
    for f, why in lo:
        print('  %-22s %s  (非默认=%d)' % (f, why, field_nondefault.get(f, 0)))

print()
print('=== 退出码语义 ===')
print('  高影响缺口 > 0 → exit 1（必须修）')
print('  仅低影响缺口   → exit 0（记录在案）')
sys.exit(1 if [f for f, _ in issues if field_nondefault.get(f, 0) >= 400] else 0)
