#!/usr/bin/env python3
"""只读调查 A：`main_1/2/3` 是怎么被触发的 —— 用户说「点非判定区也能播」。

## 用户实测（关键线索）
> 「idle 中点击**很多非判定区**（没有判定区红圈的区域）也能触发有语音的一些动作
>   （主要是 main_1/2/3）」

**⇒ 说明游戏里存在一个我们完全没实现的触发通道：点任意位置（未命中任何判定区）
   也能触发待机动作组 `main_N`。**

## 要查的三件事
```
① `main_1/2/3` 在真源 `ship_l2d.json` 里是什么（动作组名？哪个区的 action？）
② 它们有没有对应的 `draw_able_name`（若有，就是某个判定区；若无，就是「无区触发」）
③ 真源 lua 里「没有 drag 命中时的分支」做什么（`onPointDown` 的 else 路径）
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))

id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

rows = [r for r in src.values() if isinstance(r, dict)]

print('=' * 94)
print('① 全库：`action_trigger.action` 提到 main_N 的行')
print('=' * 94)

TGT = re.compile(r'^main(_\d+)?$', re.I)
hits = []
for r in rows:
    at = r.get('action_trigger')
    if not isinstance(at, dict):
        continue
    act = str(at.get('action') or '')
    if TGT.match(act):
        hits.append(r)

print(f'  命中 {len(hits)} 行')
from collections import Counter
byskin = Counter()
for r in hits:
    byskin[id2p.get(r.get('ship_skin_id'), '?')] += 1
print(f'  覆盖 {len(byskin)} 个皮肤；前 12: {dict(byskin.most_common(12))}')
print()
for r in hits[:14]:
    at = r.get('action_trigger') or {}
    print(f"  skin={id2p.get(r.get('ship_skin_id'),'?'):<20} "
          f"draw={str(r.get('draw_able_name')):<16} param={str(r.get('parameter')):<14} "
          f"action={at.get('action')!r} type={at.get('type')} "
          f"down={at.get('down')} focus={at.get('focus')}")

print()
print('=' * 94)
print('② ougen_8 的全部 `action` 值（看 main_N 在不在其中；以及 idle 相关的）')
print('=' * 94)
ou = [r for r in rows if id2p.get(r.get('ship_skin_id')) == 'ougen_8']
acts = Counter()
for r in ou:
    at = r.get('action_trigger')
    if isinstance(at, dict) and at.get('action'):
        acts[str(at['action'])] += 1
print(f'  ougen_8 的 action 值共 {len(acts)} 种:')
for a, n in sorted(acts.items()):
    mark = '  ← main' if TGT.match(a) else ''
    print(f'    {a:<24} {n}{mark}')

print()
print('=' * 94)
print('③ ougen_8 里 action 为空 / 缺 action 的圆区（可能对应「无区触发」）')
print('=' * 94)
n = 0
for r in ou:
    at = r.get('action_trigger')
    d = str(r.get('draw_able_name'))
    if not isinstance(at, dict):
        n += 1
        if n <= 8:
            print(f"  draw={d:<16} param={str(r.get('parameter')):<14} at={at!r}")
print(f'  合计 at 非 dict: {n} 行')

print()
print('=' * 94)
print('④ 真源 lua：`onPointDown` 无 drag 命中时的分支（看有没有「播 main」）')
print('=' * 94)
p = os.path.join(LUA, 'live2d.lua')
if os.path.isfile(p):
    L = open(p, encoding='utf-8', errors='ignore').read().split('\n')
    # 找 onPointDown 附近，以及 main_ 字面量
    for i, l in enumerate(L):
        if 'main_' in l or "'main'" in l:
            print(f'  [main_] {i+1:>5} | {l.strip()[:100]}')
    print()
    print('  onPointDown / onPointUp 完整段（585-635）:')
    for i in range(584, 636):
        if i < len(L):
            print(f'  {i+1:>5} | {L[i][:106]}')
else:
    print('  ✗ live2d.lua 不存在')

print()
print('=' * 94)
print('【判读】')
print('=' * 94)
print('''  · ① 若 main_N 有 draw_able_name ⇒ 它是某个判定区的 action，我们有 HitAreas 就能点到
  · ① 若 main_N **没有** draw ⇒ 它是「无区触发」，必须靠别的通道（点空白）
  · ④ 看 lua 的 onPointDown 有没有 else 分支（点空白时做什么）
''')
</script>
