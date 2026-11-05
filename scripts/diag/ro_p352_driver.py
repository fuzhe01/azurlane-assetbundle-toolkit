#!/usr/bin/env python3
"""只读调查：`Param352` 到底**由什么驱动** —— 解开一个矛盾。

## 矛盾
```
① `ro_p352_poses.py` 实测（浏览器运行时）：
     idle8 / idle9 → Param352 = **1**
     其余 11 个姿态 → **0**
② 我此前的离线扫描说「Param352 不被任何 motion3 驱动（0 命中）」
```
**⇒ 两者不可能同时成立。** 若 motion3 不驱动它，`idle9` 下它是怎么变 1 的？

## 我怀疑的扫描 bug
`motion3.json` 的曲线字段是 **`Id`**（不是 `Target`），且值是 **`"Parameters/Param352"`**
（带命名空间前缀）。我此前的扫描写的是：
```python
ids = [str(c.get('Target') or c.get('Id') or '') for c in curves]
if 'Param352' in ids:      # ← 若 Id 是 "Parameters/Param352"，这里永远 False！
```
**⇒ 这就是「0 命中」的来源，很可能是假阴性。**

## 本脚本（只读，四路证据）
```
① motion3 曲线：正确解析 `Id`，同时试「原名」与「去 Parameters/ 前缀」
② physics3.json：`Outputs` 里是否有 Param352（物理会每帧写参数）
③ 我们的代码：谁往里写（`_writeDefaults` / `curve_sets` / pins）
④ model3.json：是否有 Groups 引用它
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = 'ougen_8'
L2D = os.path.join(ROOT, 'Output', 'Live2D', MODEL)

TARGET = 'Param352'


def strip_ns(s):
    s = str(s or '')
    return s.replace('Parameters/', '').replace('Parts/', '')


print('=' * 94)
print(f'① motion3 曲线：{TARGET} 出现在哪些动作里（正确解析 Id）')
print('=' * 94)

mdir = os.path.join(L2D, 'motion')
files = sorted(f for f in os.listdir(mdir) if f.endswith('.motion3.json')) if os.path.isdir(mdir) else []
print(f'  motion3 文件 {len(files)} 个')

hits = []
raw_hits = []
all_ids = set()
for f in files:
    try:
        d = json.load(open(os.path.join(mdir, f), encoding='utf-8'))
    except Exception:
        continue
    for c in (d.get('Curves') or []):
        raw = c.get('Id') or c.get('Target') or ''
        all_ids.add(str(raw))
        if TARGET in str(raw):
            raw_hits.append((f, str(raw)))
        if strip_ns(raw) == TARGET:
            hits.append((f, raw, c))
print(f'  曲线里出现过的参数名总数（唯一）: {len(all_ids)}')
print(f'  含 "{TARGET}" 原文的曲线: {len(raw_hits)} 个文件')
for f, raw in raw_hits[:12]:
    print(f'    {f:<40} Id={raw!r}')
print(f'  规范化后等于 {TARGET}: **{len(hits)}** 个文件')
for f, raw, c in hits[:12]:
    segs = c.get('Segments') or []
    print(f'    {f:<40} Id={raw!r} 段数={len(segs)}')

# 展示曲线名样例，判断前缀形态
print()
print('  曲线名样例（前 8，看是否带 Parameters/ 前缀）：')
for x in sorted(all_ids)[:8]:
    print(f'    {x!r}')

print()
print('=' * 94)
print('② physics3.json：物理是否把 Param352 当 Output')
print('=' * 94)
pp = os.path.join(L2D, f'{MODEL}.physics3.json')
if os.path.isfile(pp):
    ph = json.load(open(pp, encoding='utf-8'))
    ins = ph.get('Input') or []
    outs = ph.get('Output') or []
    o_names = [strip_ns(o.get('Destination') or {}).get('Id') if isinstance(o.get('Destination'), dict)
               else strip_ns(o.get('Destination'))
               for o in outs]
    o_names = [x for x in o_names if x]
    print(f'  物理组: Input {len(ins)} / Output {len(outs)}')
    hit_o = [x for x in o_names if TARGET in x]
    print(f'  Output 里含 {TARGET}: **{len(hit_o)}**  {hit_o[:6]}')
    i_names = []
    for i in ins:
        src = i.get('Source') or {}
        if isinstance(src, dict):
            i_names.append(strip_ns(src.get('Id')))
    hit_i = [x for x in i_names if x and TARGET in x]
    print(f'  Input  里含 {TARGET}: {len(hit_i)}  {hit_i[:6]}')
else:
    print('  ✗ physics3.json 不存在')

print()
print('=' * 94)
print('③ model3.json：Groups / 其它引用')
print('=' * 94)
mp = os.path.join(L2D, f'{MODEL}.model3.json')
if os.path.isfile(mp):
    m3 = json.load(open(mp, encoding='utf-8'))
    for g in (m3.get('Groups') or []):
        ids = g.get('Ids') or []
        if any(TARGET in str(x) for x in ids):
            print(f'  Group {g.get("Name")!r} 含它: {ids}')
    print(f'  Groups 总数: {len(m3.get("Groups") or [])}（未列出即不含）')
else:
    print('  ✗ model3.json 不存在')

print()
print('=' * 94)
print('④ 我们的代码里谁写 Param352 / 相关机制')
print('=' * 94)
idx = os.path.join(ROOT, 'gallery_src', 'index.html')
src = open(idx, encoding='utf-8').read()
lines = src.split('\n')
pat = re.compile(r'Param352|_writeDefaults|curveSets|_curveSets|state_set_by_group')
n = 0
for i, l in enumerate(lines):
    if pat.search(l) and not l.strip().startswith(('*', '//')):
        n += 1
        if n <= 14:
            print(f'  {i+1:>5} | {l.strip()[:104]}')
print(f'  （共 {n} 处，只列前 14）')

print()
print('=' * 94)
print('【判读】')
print('=' * 94)
print('''  · ① 若有 motion3 驱动 ⇒ idle9 的 Param352=1 有真源依据 ⇒ **它不该被产品层钉死**
  · ② 若物理驱动 ⇒ 每帧由 physics 写 ⇒ 钉它会打架
  · ③ 若 model3 Groups 引用 ⇒ 它是标准参数，值由曲线/程序控制
  · ④ 看我们代码是否**自己**写了它（那才是「全局钉住」的来源）
''')
