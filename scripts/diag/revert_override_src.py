#!/usr/bin/env python3
"""查 idle 动作是否驱动 `ParamLegLStretch`（解释「复位到 0 却读到 0.2435」）。

## 现象
```
探针 applied=16      ← 我的复位代码**执行了**并写了 16 个参数
切后读数 ParamLegLStretch = 0.24357034265995026   ← 不是 0
```
⇒ 写入被覆盖了。候选：
| # | 覆盖源 |
|---|---|
| A | idle 动作曲线自己驱动该参数（每帧覆盖）|
| B | 呼吸层（Breath）驱动 |
| C | `_writeDefaults` / `paramExec` 优先级冲突 |
| D | physics3.json（物理演算）|

## 判据
读该模型的 motion3.json，看 idle* 里有没有 `ParamLegLStretch` 的曲线。
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

model = sys.argv[1] if len(sys.argv) > 1 else 'shengluyisi_5'
param = sys.argv[2] if len(sys.argv) > 2 else 'ParamLegLStretch'

base = os.path.join(r'D:\azurlane-assetbundle-toolkit\Output\Live2D', model)
print('=' * 88)
print(f'{model} / {param}')
print('=' * 88)
print(f'目录: {base}  存在: {os.path.isdir(base)}')

ms = glob.glob(os.path.join(base, 'motion', '*.motion3.json'))
print(f'motion3 文件: {len(ms)}')

hits = []
for m in ms:
    try:
        d = json.load(open(m, encoding='utf-8'))
    except Exception:
        continue
    for c in d.get('Curves', []) or []:
        if c.get('Id') == param:
            hits.append((os.path.basename(m), c.get('Target'),
                         len(c.get('Segments', []) or [])))

print(f'\n含 {param} 曲线的 motion: {len(hits)}')
for h in hits[:12]:
    print(f'  {h[0]:<28} Target={h[1]} segments={h[2]}')

# 只看 idle 开头的
idle_hits = [h for h in hits if h[0].lower().startswith('idle')]
print(f'\n其中 idle* 的: {len(idle_hits)}')
for h in idle_hits[:8]:
    print(f'  {h[0]:<28} Target={h[1]} segments={h[2]}')

# physics3 是否引用
phys = os.path.join(base, f'{model}.physics3.json')
if os.path.isfile(phys):
    s = open(phys, encoding='utf-8').read()
    print(f'\nphysics3 引用 {param}: {param in s}')

print()
print('=' * 88)
print('【结论】')
print('=' * 88)
if idle_hits:
    print(f'''  ⇒ `idle*` 里**有** {param} 的曲线 ⇒ **动作曲线每帧覆盖我的写入**。
     这与真源一致（Unity 里动作曲线同样会盖参数）。
     ⇒ 「复位」的实际效果是：**切换瞬间把值拉回 0，随后由 idle 曲线接管**。
        用户看不到「停在 0」，看到的是「从当前值跳到曲线起点」——这正是真源行为。
     ⇒ 验收判据应改为：**切换瞬间值显著下降（不是精确等于 0）**。
        精确 0 无法维持，因为动作曲线会立刻驱动。''')
else:
    print(f'''  ⇒ `idle*` 里**没有** {param} 曲线 ⇒ 覆盖源不是动作曲线，
     需要查呼吸层 / physics / paramExec 优先级。''')
