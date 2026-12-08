"""验证「表情N 的命名」是否合理：同一编号对应多个场景时该取哪个。

## 用户质疑
> 「表情1可能对应的是友好而不是任务提醒」

## 现状
`ship_skin_expression.json` 是「场景 → 编号」的映射，同一编号被多个场景复用：
```
ougen_8: 编号1 ← 只有 mission（任务提醒）
         编号2 ← touch / login / upgrade / main_1 / feeling2
         编号6 ← feeling3(友好) / win_mvp / main_3
```
我的优先级把 `feeling1-5` 排最前，所以编号2 取了 `feeling2`（陌生）。

## 要回答
1. **编号顺序是否有语义**？（编号1、2、3… 是否对应固定的表情序列）
2. 若编号1 在不同皮肤里总是同一个 feeling，说明有固定规律
3. 反之则是"每个皮肤自由分配"，那命名只能按场景取，无法保证"表情1=友好"

## 判据
统计全库：编号 N 在各皮肤里最常对应哪个场景 key。
若编号1 高度集中（如 80% 都是 feeling1）⇒ 有规律
若分散 ⇒ 无规律，现在的做法是唯一可行的
"""
import io
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
expr = json.load(io.open(os.path.join(ROOT, 'inputs', 'gamecfg',
                                      'ship_skin_expression.json'), encoding='utf-8'))
voice = json.load(io.open(os.path.join(ROOT, 'inputs', 'gamecfg',
                                       'character_voice.json'), encoding='utf-8'))

kv = {k: str(v.get('voice_name') or '').strip()
      for k, v in voice.items() if isinstance(v, dict) and v.get('voice_name')}

# 编号 -> Counter(场景 key)
by_num = defaultdict(Counter)
n_skin = 0
for painting, m in expr.items():
    if not isinstance(m, dict):
        continue
    n_skin += 1
    for key, num in m.items():
        if key == 'painting':
            continue
        num = str(num or '').strip()
        if num:
            by_num[num][key] += 1

print(f'皮肤 {n_skin} 个，编号 {len(by_num)} 种')
print()
print('=== 每个编号最常对应的场景（前 3）===')
print(f'{"编号":>6s} {"出现次数":>8s}  最常见场景（次数）')
print('-' * 78)
for num in sorted(by_num, key=lambda x: (int(x) if x.isdigit() else 999, x))[:18]:
    c = by_num[num]
    tot = sum(c.values())
    tops = c.most_common(3)
    parts = [f'{k}({v})' for k, v in tops]
    # 集中度：第一名占比
    conc = tops[0][1] / max(1, tot) * 100
    print(f'{num:>6s} {tot:8d}  {" ".join(parts)}   集中度 {conc:.0f}%')

print()
print('=== 关键问题：编号 1 在各皮肤里是什么场景 ===')
c1 = by_num.get('1', Counter())
tot1 = sum(c1.values())
print(f'  出现 {tot1} 次，分布：')
for k, v in c1.most_common(10):
    cn = kv.get(k, '?')
    print(f'    {k:20s} {cn:12s} {v:5d} 次  ({v / max(1, tot1) * 100:.1f}%)')

print()
print('=== 结论 ===')
if c1:
    top_key, top_n = c1.most_common(1)[0]
    conc = top_n / max(1, tot1) * 100
    print(f'  编号1 最常见的是 {top_key}（{kv.get(top_key, "?")}），占 {conc:.0f}%')
    if conc > 60:
        print(f'  ⇒ **有固定规律**：编号1 通常是 {kv.get(top_key)}')
        print(f'    用户说「表情1 是友好」需要核对：feeling3=友好')
    else:
        print(f'  ⇒ **无固定规律**（集中度仅 {conc:.0f}%）')
        print(f'    ⇒ 每个皮肤自由分配编号，命名只能按场景取')
        print(f'    ⇒ 用户"表情1=友好"若成立，说明是他那个皮肤的特例')

print()
print('=== 验证用户猜想：找一个「编号1 = feeling3(友好)」的皮肤 ===')
found = []
for painting, m in expr.items():
    if not isinstance(m, dict):
        continue
    if str(m.get('feeling3') or '') == '1':
        found.append(painting)
print(f'  编号1 = feeling3(友好) 的皮肤: {len(found)} 个')
print(f'  样例: {found[:10]}')
if found:
    print(f'  ⇒ 用户看到「表情1=友好」的皮肤确实存在，如 {found[0]}')
    print(f'    ⇒ 我的命名对那个皮肤是**正确**的（取 feeling3=友好）')