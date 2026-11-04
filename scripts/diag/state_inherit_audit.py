#!/usr/bin/env python3
"""查「动作间状态继承」的四个真源字段：它们才是「参数差异」的候选。

## 四个字段
| 字段 | 推测语义 |
|---|---|
| `save_parameter` | 保存哪些参数（跨动作继承）|
| `revert_action_index` | 播完后回落到 action_list 的哪个下标 |
| `revert_idle_index` | 播完后回落到哪个待机 |
| `listener_data` | 监听器数据（`change` 等）|

## 判据
哪个字段「在同一动作、不同起始状态下会给出不同结果」 ⇒ 就是它。
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
src = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

print('=' * 92)
print('「动作间状态继承」四字段审计')
print('=' * 92)
print(f'总条目 {len(rows)}')

FIELDS = ['save_parameter', 'revert_action_index', 'revert_idle_index',
          'listener_data', 'revert', 'revert_smooth', 'limit_time']

for f in FIELDS:
    vals = [r.get(f) for r in rows]
    nonempty = [v for v in vals if v not in (None, '', [], {}, 0)]
    print(f'\n▌{f}  非空 {len(nonempty)}/{len(rows)}')
    if not nonempty:
        continue
    # 类型分布
    types = collections.Counter(type(v).__name__ for v in nonempty)
    print(f'  类型: {dict(types)}')
    # 取值分布（标量）或结构（容器）
    if all(isinstance(v, (int, float)) for v in nonempty):
        c = collections.Counter(nonempty)
        print(f'  取值 top8: {c.most_common(8)}')
    elif all(isinstance(v, (list, dict)) for v in nonempty):
        # 结构样例
        cands = collections.Counter()
        for v in nonempty:
            if isinstance(v, dict):
                cands[tuple(sorted(v.keys()))] += 1
            else:
                cands[('LIST', len(v))] += 1
        print(f'  结构 top5: {cands.most_common(5)}')
        print(f'  样例: {json.dumps(nonempty[0], ensure_ascii=False)[:200]}')

# ---------- save_parameter 深查 ----------
print('\n' + '=' * 92)
print('【save_parameter 深查】—— 它若存在，最可能是「参数保留」的真源')
print('=' * 92)
sp = [(r.get('id'), r.get('parameter'), r.get('save_parameter')) for r in rows
      if r.get('save_parameter') not in (None, '', [], {}, 0)]
print(f'  非空 {len(sp)} 条')
for t in sp[:12]:
    print(f'    id={t[0]}  param={t[1]!r}  save_parameter={t[2]!r}')

# ---------- listener_data 深查 ----------
print('\n' + '=' * 92)
print('【listener_data 深查】')
print('=' * 92)
ld = [r for r in rows if r.get('listener_data') not in (None, '', [], {})]
print(f'  非空 {len(ld)} 条')
if ld:
    keys = collections.Counter()
    for r in ld:
        d = r.get('listener_data')
        if isinstance(d, dict):
            for k in d:
                keys[k] += 1
    print(f'  子键分布: {keys.most_common(10)}')
    print(f'  样例: {json.dumps(ld[0].get("listener_data"), ensure_ascii=False)[:300]}')

print('\n' + '=' * 92)
print('【结论】')
print('=' * 92)
print('''
  需要看上面哪个字段「非空且结构复杂」——
  那个字段就是「动作间状态继承」的真源，也就是「参数差异」的来源候选。
''')
