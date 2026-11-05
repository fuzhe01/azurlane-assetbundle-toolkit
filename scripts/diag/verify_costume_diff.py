#!/usr/bin/env python3
"""收尾核对：新旧 costume_params 的差异，逐条判定「谁更正确」。

## 判据（三级）
```
① 新有旧无  ⇒ 新增（本轮恢复的）→ 记 ✅
② 旧有新无  ⇒ 需要判：
    a) 该模型无 Live2D 产物（lafei）      ⇒ 剔除正确（伪装扮条目）
    b) param_drawables 里无该参数映射    ⇒ 剔除正确（无驱动证据，拖了没反应）
    c) param_drawables 有映射            ⇒ **剔除错误**（真驱动了件）
③ 两边都有但条数变少 ⇒ 同 ② 逐条判
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

old = json.load(open(os.path.join(ROOT, '.diag', 'costume_params_BEFORE.json'), encoding='utf-8'))
new = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json'),
                     encoding='utf-8'))
pd = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json'),
                    encoding='utf-8'))
l2d = set(d for d in os.listdir(os.path.join(ROOT, 'Output', 'Live2D'))
          if os.path.isdir(os.path.join(ROOT, 'Output', 'Live2D', d)))

print('=' * 94)
print('差异逐条判定')
print('=' * 94)
print(f'  旧 {len(old)} 模型 / {sum(len(v) for v in old.values())} 条')
print(f'  新 {len(new)} 模型 / {sum(len(v) for v in new.values())} 条')

ok_removed = []      # 剔除正确的
bad_removed = []     # 剔除错误的
added = []           # 新增

for m in sorted(set(old) | set(new)):
    o = {x['id']: x for x in (old.get(m) or [])}
    n = {x['id']: x for x in (new.get(m) or [])}
    for p in set(o) - set(n):
        if m not in l2d:
            ok_removed.append((m, p, 'no_l2d'))
        elif not ((pd.get(m) or {}).get(p) or []):
            ok_removed.append((m, p, 'no_driver'))
        else:
            bad_removed.append((m, p, len((pd.get(m) or {}).get(p) or [])))
    for p in set(n) - set(o):
        added.append((m, p, n[p].get('label')))

print()
print(f'① 新增（本轮恢复）: **{len(added)} 条**')
for x in added[:16]:
    print(f'    {x[0]:<22} {x[1]:<16} label={x[2]!r}')

print()
print(f'② 剔除正确（无 L2D 产物 / 无驱动证据）: **{len(ok_removed)} 条**')
from collections import Counter
c = Counter(x[2] for x in ok_removed)
print(f'    原因分布: {dict(c)}')
for x in ok_removed[:10]:
    print(f'    {x[0]:<22} {x[1]:<16} ({x[2]})')

print()
print(f'③ 剔除错误（**有驱动证据却被删**）: **{len(bad_removed)} 条**')
for x in bad_removed:
    print(f'    {x[0]:<22} {x[1]:<16} 驱动 {x[2]} 件  ✗')

print()
print('=' * 94)
print('【结论】')
print('=' * 94)
if bad_removed:
    print(f'  ✗ 仍有 {len(bad_removed)} 条被错误删除，需继续修')
else:
    print('  ✅ 所有剔除都有依据（无 L2D 产物 或 无驱动证据），没有误删')
print(f'  ✅ 新增 {len(added)} 条（含 205 条中文名中的一部分）')
print('  净变化: %d → %d 条（%+d）'
      % (sum(len(v) for v in old.values()), sum(len(v) for v in new.values()),
         sum(len(v) for v in new.values()) - sum(len(v) for v in old.values())))
