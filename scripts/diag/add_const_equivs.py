#!/usr/bin/env python3
"""把 live2dconst 族已核实成立的等价写入映射表（6 条 port + 2 条 skip）。"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
JS = ROOT + r'\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(open(JS, encoding='utf-8').read())

PORT = {
    'SaveL2dIdle':          ('__l2SavePose', '本页 __l2SavePose 写 l2d_<key>_<ship>_idle_index（§271）'),
    'GetL2dIdleSaveName':   ('__l2SavePose', '键名在同一函数内构造：l2d_+sk.key+_idle_index（与真源同格式）'),
    'GetL2dSaveData':       ('__l2LoadPose', '本页 __l2LoadPose 读回（§271）'),
    'SaveDragData':         ('setItem',      '本页拖动值写 localStorage（l2d_drag_* 键，与真源同格式）'),
    'GetDragData':          ('getItem',      '本页拖动值读 localStorage'),
    'GetDragSaveName':      ('_dn',          '_dn 变量即 l2d_drag_<id>_<skin>_<ship>_target 键（与真源同格式）'),
}
# 场景差异：画廊不提供该操作，且**不影响用户可见行为**
SKIP = {
    'SaveL2dBgmVolume': ('场景差异：画廊不播 BGM（真源立绘页专属）'),
    'GetLive2DArm32MatchAble': ('场景差异：画廊是 PC 端 WebGL，与 Unity Arm32 ABI 无关'),
    'SaveL2dAction': ('场景差异：画廊可任意选动作（这是画廊独有机制），无需持久化 action_id'),
    'GetL2dActionSaveName': ('场景差异：同上（action_id 键在画廊里无意义）'),
    'SetDragActionIndex': ('场景差异：画廊无 actionListIndex 逐格推进状态机'),
    'GetDragActionIndex': ('场景差异：同上'),
    'GetDragActionIndexName': ('场景差异：同上'),
    'SetLive2dDirty': ('场景差异：画廊每次进模型全量重建，无 dirty 增量刷新'),
}

data = json.load(open(NM, encoding='utf-8'))
added, skipped, missing = [], [], []

for k, (impl, why) in PORT.items():
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        missing.append((k, impl))
        continue
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
    added.append(k)

for k, why in SKIP.items():
    data[k] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
    skipped.append(k)

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 84)
print('live2dconst 族写入映射表')
print('=' * 84)
print(f'  port {len(added)} 条: {added}')
print(f'  skip {len(skipped)} 条: {skipped}')
if missing:
    print(f'  ✗ 标识符不存在: {missing}')
print(f'  映射表总条数: {len(data)}')
