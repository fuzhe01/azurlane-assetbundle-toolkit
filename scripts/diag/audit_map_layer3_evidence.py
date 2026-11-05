#!/usr/bin/env python3
"""第 3 层：**已有实测证据的映射**汇总核对。

## 判据
本项目已"实际验收过"的机制（有 CDP 实测记录）⇒ 那些映射**证据充分**，
不需要再审；剩下那些"只有静态比对"的，标注为「静态通过，未实测」。

## 已有实测的机制（都出自本会话的验收脚本）
```
verify_two_feet.py        → TouchDrag17 / ShoeOff 切换（§270）
verify_blank_main.py      → main_N 空白触发（§271 前）
verify_pose_resume.py     → 跨会话姿态恢复（§271）
verify_revert.py          → revert 延迟毫秒（§270）
verify_action_array.py    → 数组型 action（§272）
verify_type10.py          → type=10 进度阈值（§274/§275）
verify_cooldown.py        → 冷却/互斥三件套（§277）
verify_react_pos.py       → react_pos 连续跟随（§278）
verify_idle_change.py     → changeIdleIndex（§281）
verify_delay_reset.py     → delay 门 + checkResetTriggerTime（§282）
l2d_parts_snap_verify.py  → parts 拖动吸附
rel_link_accept.py        → relation 联动
interact_verify.py        → 交互五项（每轮回归都跑）
talk_verify.py            → 语音（既存失败但跑了）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

# 真源函数 → 已有实测证据的脚本
EVIDENCE = {
    'checkClickAction': ['interact_verify.py'],
    'isActionTriggerAble': ['verify_cooldown.py'],
    'triggerAction': ['verify_cooldown.py'],
    'setTriggerActionFlag': ['verify_cooldown.py'],
    'changeTriggerFlag': ['verify_cooldown.py'],
    'resetNextTriggerTime': ['verify_cooldown.py'],
    'checkResetTriggerTime': ['verify_delay_reset.py'],
    'setParameterRevert': ['verify_revert.py'],
    'checkReset': ['verify_revert.py'],
    'changeParamaterValue': ['verify_revert.py'],
    'fillterAction': ['verify_action_array.py'],
    'getChangeCheckName': ['verify_idle_change.py'],
    'changeIdleIndex': ['verify_idle_change.py'],
    'changeActionIdle': ['verify_idle_change.py'],
    'updateRelationValue': ['rel_link_accept.py'],
    'addRelationComData': ['rel_link_accept.py'],
    'clearRelationValue': ['rel_link_accept.py'],
    'fixRelationParameter': ['rel_link_accept.py'],
    'getRelationParameterList': ['rel_link_accept.py'],
    'updateReactValue': ['verify_react_pos.py'],
    'setReactPos': ['verify_react_pos.py'],
    'updatePartsParameter': ['l2d_parts_snap_verify.py'],
    'updateTrigger': ['verify_type10.py', 'verify_blank_main.py'],
    'updateStepData': ['verify_type10.py'],
    'saveData': ['verify_pose_resume.py'],
    'loadData': ['verify_pose_resume.py'],
    'SaveL2dIdle': ['verify_pose_resume.py'],
    'GetL2dSaveData': ['verify_pose_resume.py'],
    'playL2dVoice': ['talk_verify.py'],
    'onPointDown': ['interact_verify.py'],
    'onPointUp': ['interact_verify.py'],
    'onPointDrag': ['interact_verify.py'],
    'IsTouchAble': ['interact_verify.py'],
    'getIgnoreReact': ['interact_verify.py'],
    'enablePlayAction': ['interact_verify.py'],
    'setIgnoreActions': ['interact_verify.py'],
    'applyActiveData': ['interact_verify.py'],
    'getDragEnable': ['interact_verify.py'],
}

data = json.load(open(NM, encoding='utf-8'))
tested, static_only = [], []
for k, v in sorted(data.items()):
    if v.get('kind') == 'skip' or not v.get('impl'):
        continue
    if k in EVIDENCE:
        tested.append((k, v['impl'], EVIDENCE[k]))
    else:
        static_only.append((k, v['impl']))

print('=' * 90)
print('第 3 层：实测证据覆盖情况')
print('=' * 90)
print(f'  有实测证据的映射: **{len(tested)}** 条')
print(f'  仅静态比对（未实测）: {len(static_only)} 条')
print()
print('【✅ 有实测证据】')
for k, impl, ev in tested:
    print(f'  {k:<26} → {impl:<18} {", ".join(ev)}')
print()
print('【△ 仅静态通过（未实测）】')
for k, impl in static_only:
    print(f'  {k:<26} → {impl}')

os.makedirs(ROOT + r'\docs\spec', exist_ok=True)
with open(ROOT + r'\docs\spec\l2d_map_evidence.json', 'w', encoding='utf-8') as f:
    json.dump({'tested': [{'fn': a, 'impl': b, 'evidence': c} for a, b, c in tested],
               'static_only': [{'fn': a, 'impl': b} for a, b in static_only]},
              f, ensure_ascii=False, indent=1)
print()
print(f'  产物: docs/spec/l2d_map_evidence.json')
