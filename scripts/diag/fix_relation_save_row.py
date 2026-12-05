"""修正 getRelationSaveData 那行：从 ❌ 改为 ⚠️（有实现但键名/值源不同）。

## 核实
真源 `getRelationSaveData`（L1494-1500）返回 `{drag_x: offsetDragX, drag_y: offsetDragY}`，
存档名由 `live2dconst.lua:35-36 GetDragSaveName` 生成：
  `l2d_relation_<dragId>_<skinId>_<shipId>_drag_` + x/y

我们 L12310-12313 实际存在：
  `l2d_relation_<draw>_<param>_<skinKey>_<skinId>_drag_` + x/y
  值来自 `_relStateOf(cfg).tgtX / tgtY`

⇒ **功能在，但两处不同**：
  ① 键的组成：真源用 dragId；我们用 draw+param+skinKey（多两段）
  ② 值来源：真源是 offsetDragX/Y；我们是 relation 状态的目标值 tgtX/tgtY
⇒ 定 ⚠️（有偏离），不是 ❌（未实现）
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

OLD_FRAG = '`_saveDragTargets` 里 relation.xy 分支（L12307+）'
NEW_FRAG = '`_saveDragTargets` 的 relation.xy 分支（L12307-12315）'

if OLD_FRAG in s:
    s = s.replace(OLD_FRAG, NEW_FRAG, 1)

# 找到 getRelationSaveData 所在行，整行替换
lines = s.split('\n')
for i, ln in enumerate(lines):
    if ln.startswith('| `L1494-1500`') and 'getRelationSaveData' in ln:
        lines[i] = (
            '| `L1494-1500` | `getRelationSaveData` | — | '
            '`_saveDragTargets` 的 relation.xy 分支（L12307-12315） | '
            '读真源 L1494-1500 + 读实现 L12310-12313 + 对照 `live2dconst.lua:35-36` 存档名格式 | '
            '`⚠️` | '
            '真源返回 `{drag_x: offsetDragX, drag_y: offsetDragY}`，存档名 `l2d_relation_<dragId>_'
            '<skinId>_<shipId>_drag_` + x/y。'
            '我们**功能在**，但两处不同：'
            '① 键的组成用 `draw+param+skinKey`（真源用 `dragId`）；'
            '② 值取 relation 状态目标值 `tgtX/tgtY`（真源取 `offsetDragX/Y`）。'
            '⇒ 跨会话恢复时「键名不匹配旧档 / 值语义略有差异」，但不会崩 |'
        )
        break

io.open(P, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
print('已修正 getRelationSaveData 行')
