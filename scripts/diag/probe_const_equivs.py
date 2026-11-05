#!/usr/bin/env python3
"""核实 `live2dconst.lua` 存档键名族在本页的真实等价（逐条给证据）。"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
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

# 真源函数 → 本页**真实标识符**（不是字段名，是函数/表达式）
# 键名族：本页用内联表达式构造同一个键，不是独立函数 ⇒ 映射到该构造表达式里的**变量名**
CAND = {
    'SaveL2dIdle':          ('__l2SavePose', '本页 __l2SavePose 写 l2d_<key>_<ship>_idle_index（§271）'),
    'GetL2dIdleSaveName':   ('__l2SavePose', '键名在同一函数内构造：l2d_+sk.key+_idle_index'),
    'GetL2dSaveData':       ('__l2LoadPose', '本页 __l2LoadPose 读回（§271）'),
    'SaveDragData':         ('setItem',      '本页拖动值写 localStorage（l2d_drag_* 键）'),
    'GetDragData':          ('getItem',      '本页拖动值读 localStorage'),
    'GetDragSaveName':      ('_dn',          '_dn 变量即 l2d_drag_<id>_<skin>_<ship>_target 键'),
    'ClearLive2dSave':      (None,           '本页无「清空全部 l2d 存档」入口（画廊不提供该操作）'),
    'SaveL2dAction':        (None,           '本页不持久化 action_id（画廊可任意选动作，无需记住）'),
    'GetL2dActionSaveName': (None,           '同上'),
    'SetDragActionIndex':   (None,           '本页无 actionListIndex 持久化'),
    'GetDragActionIndex':   (None,           '同上'),
    'GetDragActionIndexName': (None,         '同上'),
    'GetRelationData':      (None,           '本页无 relation 存档（画廊不持久化联动值）'),
    'GetRelationName':      (None,           '同上'),
    'SetRelationData':      (None,           '同上'),
    'SaveL2dBgmVolume':     (None,           '画廊不播 BGM（场景差异）'),
    'SetLive2dDirty':       (None,           '本页无 dirty 标记（每次进模型全量重建）'),
    'GetLive2DArm32MatchAble': (None,        '画廊无 Arm32 兼容判定（PC 端 WebGL，与 Arm32 无关）'),
}

print('=' * 92)
print('live2dconst.lua 存档键名族：本页等价核查')
print('=' * 92)
ok, todo, skip = [], [], []
for k, (impl, why) in sorted(CAND.items()):
    if impl is None:
        # 区分「场景差异（skip）」与「该实现（todo）」
        if any(w in why for w in ('场景差异', '不播 BGM', 'Arm32 无关')):
            skip.append((k, why))
            print(f'  ⊘ {k:<26} SKIP  {why[:56]}')
        else:
            todo.append((k, why))
            print(f'  ✗ {k:<26} TODO  {why[:56]}')
        continue
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        todo.append((k, why + '（标识符未找到）'))
        print(f'  ✗ {k:<26} 标识符 {impl} 不存在')
        continue
    ok.append((k, impl, n, why))
    print(f'  ✅ {k:<26} → {impl:<16} hits={n:<3} {why[:44]}')

print()
print(f'  等价成立 {len(ok)} / 待实现 {len(todo)} / 场景差异 {len(skip)}')
