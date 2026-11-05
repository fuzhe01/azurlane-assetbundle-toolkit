#!/usr/bin/env python3
"""核实「清单 todo 但可能已实现」的 21 个函数在代码里的真实状态。"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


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


code = strip_comments(open(P, encoding='utf-8').read())

# 每个函数：候选的本页等价标识符（人工判定用）
CANDS = {
    'TriggerAction': ['CheckStopDrag', '__l2ApplyStopDrag'],
    'loadLive2dData': ['__l2LoadPose', '__l2PersistApplied', '__l2PendingTargets'],
    'saveLive2dData': ['__l2SavePose', '__l2SaveDragTargets'],
    'GetDragBounds': ['__costumeScreenOf', 'geomOf'],
    'addRelationComData': ['relRowsForDraw', '_relRowsOf'],
    'clearRelationValue': ['relClearAll', '__l2RelClearAll'],
    'fixRelationParameter': ['_relFix', '__l2RelFix'],
    'GetRelationData': ['__l2RelLive', '_relStateOf'],
    'SetRelationData': ['__l2SaveDragTargets', 'l2d_relation_'],
    'GetRelatonName': [],
    'GetXiaQiDrags': [],
    'GetXiaQiLastDrag': [],
    'GetXiaQiMatchsIndex': [],
    'GetXiaQiState': [],
    'createDrags': ['STATE_TOGGLES', 'buildCosGeo'],
    'clearDrags': ['STATE_TOGGLES'],
    'GetDragsCount': ['STATE_TOGGLES'],
    'onLoaded': [],
    'SetData': [],
    'SetParent': [],
    'MatchIdleBlackList': [],
    'MatchPlayingList': [],
    'SetSortingModeFrontZ': [],
    'setSortingModeFrontZ': [],
    'UpdateL2dSortMode': [],
    'updateL2dSortMode': [],
    'GetRelationName': [],
}

print('=' * 92)
print('核实：清单 todo 的 27 个函数 —— 代码里的候选等价实现')
print('=' * 92)
for fn, cands in sorted(CANDS.items()):
    name_hits = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(fn) + r'(?![A-Za-z0-9_])', code))
    line = f'  {fn:<26} 同名={name_hits}'
    if cands:
        marks = []
        for c in cands:
            n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(c), code))
            marks.append(f'{c}={n}')
        line += '  候选: ' + ' '.join(marks)
    print(line)
