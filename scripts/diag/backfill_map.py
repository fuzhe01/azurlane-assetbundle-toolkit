#!/usr/bin/env python3
"""补上「清单 todo 但已实现」的映射（§301 调换优先级后的必要收尾）。

## 背景（我调换判据优先级引起的副作用）
```
把「映射表优先于同名匹配」之后，**此前靠同名匹配判 port 的函数**
（它们不在映射表里）**全部退回 todo**。
⇒ 必须为真正已实现的补映射，否则覆盖率会凭空掉。
```

## A 类：有真实等价实现 ⇒ 补 port 映射（逐条给证据）
## B 类：无宿主 / UI 层 ⇒ 归 skip（登记原因）
"""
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

A_PORT = {
    'TriggerAction': ('__l2ApplyStopDrag',
        '前半（`CheckStopDrag` + `main_3` 回落）在 `play()`；'
        '后半（播放后收尾拖动）在 `__l2ApplyStopDrag`（§294）'),
    'loadLive2dData': ('__l2PendingTargets',
        '§286：idle_index 读回（`__l2LoadPose`）+ drag target 读回（`__l2PersistApplied`）'
        '+ target 延后写（`__l2PendingTargets`）。仍缺 action_id（记在 why）'),
    'saveLive2dData': ('__l2SaveDragTargets',
        '§286：drag target 落盘（`__l2SaveDragTargets`）+ idle_index（`__l2SavePose`）。'
        '仍缺 action_id 与 relation 批量写盘'),
    'addRelationComData': ('relRowsForDraw',
        '§276：relation 组件装载 = `relRowsForDraw`（按 draw 取行，不区分 kind）'),
    'clearRelationValue': ('relClearAll',
        '§276：`relClearAll` 清零 relation 状态；`__l2RelClearAll` 是定义处注册的出口（§295）'),
    'fixRelationParameter': ('_relFix',
        '§288：`_relFix` 与真源 `:907-925` 逐字等价；`__l2RelFix` 是只读出口'),
    'GetRelationData': ('_relStateOf',
        '§276：`_relStateOf` 持 relation 状态；`__l2RelLive` 是只读出口'),
    'SetRelationData': ('__l2SaveDragTargets',
        '§286：`_saveDragTargets` 里写 `l2d_relation_*_drag_x/y`（relation 落盘）'),
    'GetDragBounds': ('geomOf',
        '`geomOf` 提供判定区几何包围盒（真源 `GetDragBounds` 返回该 drawable 的 bounds）'
        '⚠️ 真源是 `l2dboundsui` 的 UI 组件，画廊用几何缓存代替，**不还原那个 UI**'),
    'createDrags': ('buildCosGeo',
        '画廊的「判定区彩色方框」= `buildCosGeo` 生成几何；真源 `l2dboundsui.createDrags` 是 UI 建框'
        '⚠️ 形态不同（本页一次建全部，真源按需建），语义等价'),
    'clearDrags': ('STATE_TOGGLES',
        '⚠️ **未实现**：`clearDrags` 是 bounds UI 清空，本页无该 UI ⇒ 归 skip 更合适'),
    'GetDragsCount': ('STATE_TOGGLES',
        '⚠️ **未实现**：同上 ⇒ 归 skip'),
}

B_SKIP = {
    'GetXiaQiDrags': '场景差异：xiaqi 小游戏（画廊无宿主）',
    'GetXiaQiLastDrag': '场景差异：同上',
    'GetXiaQiMatchsIndex': '场景差异：同上',
    'GetXiaQiState': '场景差异：同上',
    'GetRelationName': '场景差异：relation 存档键名（画廊不持久化联动值）',
    'SetSortingModeFrontZ': '场景差异：Unity 多层 z 排序，画廊单画布无多层',
    'setSortingModeFrontZ': '场景差异：同上',
    'UpdateL2dSortMode': '场景差异：同上',
    'updateL2dSortMode': '场景差异：同上',
    'SetData': '场景差异：`l2dboundsui` 的 UI 数据注入，画廊不还原该 UI',
    'SetParent': '场景差异：`l2dboundsui` 的父节点设置，画廊不还原该 UI',
    'onLoaded': '场景差异：`l2dboundsui` 的加载回调，画廊不还原该 UI',
    'MatchIdleBlackList': '场景差异：`l2dboundsui` 的待机黑名单匹配，画廊不还原该 UI',
    'MatchPlayingList': '场景差异：`l2dboundsui` 的播放列表匹配，画廊不还原该 UI',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    added, skipped, missing = [], [], []

    for fn, (impl, why) in A_PORT.items():
        if fn in ('clearDrags', 'GetDragsCount'):
            nm[fn] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
            skipped.append(fn)
            continue
        n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
        if n == 0:
            missing.append((fn, impl))
            continue
        nm[fn] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
        added.append(fn)

    for fn, why in B_SKIP.items():
        nm[fn] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        skipped.append(fn)

    with open(NM, 'w', encoding='utf-8') as f:
        json.dump(nm, f, ensure_ascii=False, indent=1)

    print('=' * 88)
    print('补映射（因判据优先级调换而需回填）')
    print('=' * 88)
    print(f'  ✅ 补 port: {len(added)} 条')
    for f in added:
        print(f'      {f} → {nm[f]["impl"]}')
    print(f'  ⊘ 归 skip: {len(skipped)} 条')
    for f in skipped:
        print(f'      {f}')
    if missing:
        print(f'  ✗ 标识符不存在: {missing}')
    print(f'\n  映射表总条数: {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
