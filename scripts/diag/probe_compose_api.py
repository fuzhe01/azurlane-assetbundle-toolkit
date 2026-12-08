"""X / X_n 精确对齐：**从合成源头拿变换关系**，不再靠图像匹配。

## 决定性证据（本轮看图 + 读源码）
1. 看图（`yixian_2` 并排）：人物/屏风/桌子/地板**完全一致**，
   只是 `_n` 画框外的留白被裁掉 ⇒ **同一幅画**。
2. 源码 `compose_paintings_v2.py` L513-514 注释：
   > 「`_n`（无背景版）皮肤的 `bj` 背景节点恒为 False，与「`_n` 就是不显示背景」的语义对上」
   ⇒ `_n` 是**同一个 prefab 关掉背景节点后重新渲染**的。

## 为什么两次渲染的构图会不同
`render()` 返回 `canvas, cinfo, (ox, oy, cw, ch)`：
- `ox, oy` = 画布原点在**世界坐标**里的位置（≤0）
- `cw, ch` = 画布尺寸
两次渲染（X 与 X_n）的画布可能**尺寸与原点都不同** ⇒ 人物在画布里的相对位置不同
⇒ 这正是所有图像匹配方法失效的原因（我一直在找单一 scale+平移）。

## 正确算法
两次渲染的**世界坐标**是同一套 ⇒ 画布坐标 → 世界坐标的映射：
```
world = (canvas_px + origin) * world_per_px
```
若两次渲染的 `world_per_px` 相同（同一相机），
则 X_n 的画布坐标 `p` 对应 X 的画布坐标 `p' = p + (origin_n - origin_x) / scale_n`
⇒ **纯平移，无缩放**！

⇒ 但成品图被 bbox 裁过 ⇒ 最终变换：
```
X_n 成品坐标 → X 成品坐标 = (crop_n 偏移 + 平移 - crop_x 偏移)
```

## 本脚本
重跑一次合成（只渲 X 和 X_n 两个），把 `LAST_CANVAS` 落盘并算出对齐参数。
"""
import io
import json
import os
import sys

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit')

import compose_paintings_v2 as CP

print('=== 模块可导入 ✓ ===')
print('LAST_CANVAS 存在:', hasattr(CP, 'LAST_CANVAS'))
print('FACE_GATE 存在:', hasattr(CP, 'FACE_GATE'))

# 看有哪些可用的入口
for n in dir(CP):
    if n.startswith('_'):
        continue
    if callable(getattr(CP, n)) and n in ('render', 'paintingface_face', 'main',
                                          'load_bundle', 'compose_one'):
        print('  函数:', n)

print()
print('=== main 的参数 ===')
import inspect
try:
    print(inspect.signature(CP.main))
except Exception as e:
    print('  ', e)