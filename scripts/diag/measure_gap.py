#!/usr/bin/env python3
"""核心问题：**完美还原游戏 Live2D 需要什么，我们还差多少**（只读测量）。

## 为什么问这个
用户：「到底该怎么完美还原游戏里的 live2d？和游戏中不同的细节还有很多。」

本脚本不做推断，只量化三个事实：
```
① 真源业务层（live2d*.lua）有多大 —— 需要还原的**全部机制面**
② 我们已覆盖多少 —— 按函数名比对
③ 差的那部分**是什么类型**（UI/存档/联机 vs 渲染/交互机制）
```
"""
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
JS = os.path.join(ROOT, 'gallery_src', 'index.html')

CORE = ['live2d.lua', 'live2ddrag.lua', 'live2dpainting.lua',
        'live2dconst.lua', 'live2dextend.lua', 'l2dboundsui.lua']

js = open(JS, encoding='utf-8').read()

print('=' * 94)
print('① 核心文件规模（这 6 个是 Live2D 的全部业务逻辑）')
print('=' * 94)

total_lines = 0
total_fns = 0
per = {}
for name in CORE:
    p = os.path.join(LUA, name)
    if not os.path.isfile(p):
        continue
    t = open(p, encoding='utf-8', errors='ignore').read()
    lines = t.count('\n') + 1
    fns = set(m.group(1) for m in re.finditer(r'slot0\.(\w+)\s*=\s*function', t))
    total_lines += lines
    total_fns += len(fns)
    per[name] = (lines, fns)
    print(f'  {name:<22} {lines:>5} 行   {len(fns):>3} 个函数（slot0. 定义）')

print(f'  {"合计":<22} {total_lines:>5} 行   {total_fns:>3} 个函数')

print()
print('=' * 94)
print('② 我们的 JS 覆盖了其中多少')
print('=' * 94)

all_fns = set()
for name, (lines, fns) in per.items():
    all_fns |= fns

covered = sorted(f for f in all_fns if re.search(r'\b' + re.escape(f) + r'\b', js))
missing = sorted(f for f in all_fns if f not in covered)

print(f'  真源核心函数 {len(all_fns)} 个')
print(f'  JS 里出现同名: **{len(covered)}** ({len(covered)/len(all_fns)*100:.1f}%)')
print(f'  未出现: **{len(missing)}**')

print()
print('  已覆盖（前 40）:')
for f in covered[:40]:
    print(f'    ✅ {f}')

print()
print('=' * 94)
print('③ 未覆盖函数的**类型分布**（决定「还差什么」）')
print('=' * 94)

CATS = [
    ('UI/面板/按钮', re.compile(r'UI|Panel|Button|Layer|Interface|Display|Show|Hide|Open|Close|Orbit|Icon|Label|Text|Word', re.I)),
    ('存档/持久化', re.compile(r'Save|Load|Data|Prefs|Store|Clear|Reset|Init', re.I)),
    ('联机/事件', re.compile(r'Listener|Event|Callback|Notice|OnEvent|Trigger|Notify|Refresh\w*Flag', re.I)),
    ('物理/口型/相机', re.compile(r'Physic|Mouth|Lip|Gyro|Camera|Look|Focus|Gaze|Angle', re.I)),
    ('动作/播放', re.compile(r'Motion|Action|Idle|Play|Stop|Queue|Reserve|Fallback|Complete|Drag', re.I)),
    ('参数/值', re.compile(r'Param|Value|Target|Smooth|Range|Fix|Clamp|Blend|Add|Remove', re.I)),
]

buckets = {c[0]: [] for c in CATS}
other = []
for f in missing:
    hit = False
    for label, rx in CATS:
        if rx.search(f):
            buckets[label].append(f)
            hit = True
            break
    if not hit:
        other.append(f)

for label, _ in CATS:
    lst = buckets[label]
    print(f'  {label:<16} {len(lst):>3} 个')
    print(f'    {lst[:10]}')
print(f'  {"其它":<16} {len(other):>3} 个')
print(f'    {other[:14]}')

print()
print('=' * 94)
print('【结论 —— 差的是什么】')
print('=' * 94)
print(f'''  · 真源核心业务层: **{total_lines} 行 / {total_fns} 函数**
  · 我们的 JS: 8440 行 / 覆盖核心函数名 **{len(covered)}/{len(all_fns)} = {len(covered)/len(all_fns)*100:.1f}%**
  · 未覆盖 {len(missing)} 个，其中:
      UI/面板类  {len(buckets['UI/面板/按钮'])}    ← 画廊不需要还原（不是 Live2D 渲染机制）
      存档/持久化 {len(buckets['存档/持久化'])}    ← 部分需要（跨会话保留见 §230 已做）
      联机/事件   {len(buckets['联机/事件'])}    ← 需要（listener 事件链）
      物理/口型/相机 {len(buckets['物理/口型/相机'])}  ← 需要（部分已做）
      动作/播放   {len(buckets['动作/播放'])}    ← **最需要**（这才是「细节不同」的主因）
      参数/值     {len(buckets['参数/值'])}    ← **最需要**
''')
