#!/usr/bin/env python3
"""只读：查「空 drawAbleName 的 drag 对象」是否有**别的**激活入口。

## 我方已确立（读代码得出，不是猜测）
```
live2ddrag.lua:235-254  startDrag —— **本身不检查 drawAbleName 是否为空**
live2ddrag.lua:242-243  它是 `_active = true` 的唯一入口（另有 1535 置 false）
live2ddrag.lua:585-604  onPointDown —— 只有 `GetDragPart() > 0` 时，
                        遍历 `slot0.drags` 找 `drawAbleName == 该区名` 的对象并 startDrag
live2ddrag.lua:523-525  **`drawAbleName == ""` 的对象不会被插进 dragParts**
```
**⇒ 空名字的 drag 无法通过 `GetDragPart()` 被选中 ⇒ `onPointDown` 启动不到它。**

## 那它靠什么激活？
候选：
```
A) `updateActiveState` / 某个 tick 直接调 startDrag（不走 GetDragPart）
B) `addListener` / `onListenerTrigger` 里另有入口
C) 它根本不靠点击，而是靠 `updateTrigger` 的 `_active` 之外的路径（如 actionTrigger.active==1）
D) 它压根不参与点击，`main_N` 来自别的机制（如待机轮播）
```

## 本脚本（只读）逐项查
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
F = os.path.join(LUA, 'live2ddrag.lua')
L = open(F, encoding='utf-8', errors='ignore').read().split('\n')

print('=' * 94)
print('① 全文件里所有 `startDrag` 的调用点（谁在启动 drag）')
print('=' * 94)
for i, l in enumerate(L):
    if re.search(r'(?<!\.)\bstartDrag\s*\(', l) and 'startDrag = function' not in l:
        print(f'  {i+1:>5} | {l.strip()[:110]}')

print()
print('=' * 94)
print('② `actionTrigger.active` 的用法（1227 行提到它）')
print('=' * 94)
for i, l in enumerate(L):
    if 'actionTrigger.active' in l or "'active'" in l:
        print(f'  {i+1:>5} | {l.strip()[:110]}')

print()
print('=' * 94)
print('③ 1210-1260（`_active` 与 actionTrigger.active 那段）')
print('=' * 94)
for i in range(1209, 1261):
    if i < len(L):
        print(f'  {i+1:>5} | {L[i][:112]}')

print()
print('=' * 94)
print('④ `updateActiveState` 的调用者（谁在推进 _active）')
print('=' * 94)
for i, l in enumerate(L):
    if 'updateActiveState' in l:
        print(f'  {i+1:>5} | {l.strip()[:110]}')

print()
print('=' * 94)
print('【判读】')
print('=' * 94)
print('''  · ① 若 startDrag 只在 onPointDown 里被调 ⇒ 空名字 drag **确实无法靠点击启动**
  · ②③ 若 `actionTrigger.active == 1` 是另一条通路 ⇒ 那才是 main_N 的入口
  · ④ 看 updateActiveState 由谁驱动（若由 ticker 驱动，则空名字 drag 每帧都在判 active）
''')
