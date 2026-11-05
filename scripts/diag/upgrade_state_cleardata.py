#!/usr/bin/env python3
"""把本轮新 port 的 2 个机制写入映射表（它们此前是 TODO 被第 4 层退回的）。"""
import json
import os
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

NEW_PORT = {
    'GetLive2DStateData': ('__l2StateData',
        '本轮 port：返回 {idleIndex, isPlaying, ignoreReact, actionName} 状态快照'
        '（真源 `live2d.lua:1259-1266`）。实测四字段随姿态变化：'
        'idle→0 / idle9→9 / touch_drag1→isPlaying=true'),
    'clearData': ('__l2ClearDragData',
        '本轮 port：按 `revert==-1` 复位五样（delayTargetTime/参数值/relation；'
        'actionListIndex 本页无此概念）。**必须先撤装扮 pin 再写**，'
        '否则被 `P_COSTUME(40) > P_STATE(30)` 拦掉（实测 commit 采样 null→{"ShoseOff":0}）'),
}

data = json.load(open(NM, encoding='utf-8'))
for k, (impl, why) in NEW_PORT.items():
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        print(f'  ✗ {k}: {impl} 不存在，跳过')
        continue
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
    print(f'  ✅ {k} → {impl} (hits {n})')

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print(f'\n映射表总条数: {len(data)}')
