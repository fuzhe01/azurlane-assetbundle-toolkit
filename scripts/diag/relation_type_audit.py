#!/usr/bin/env python3
"""relation_parameter 四种类型（101-104）的真源审计。

## 真源（`live2ddrag.lua:841-901` updateRelationValue）
```lua
relation_type_drag_x(101)       → slot10 = offsetDragX or start  → 目标 = 该值
relation_type_drag_y(102)       → slot10 = offsetDragY or start
relation_type_action_index(103)→ slot10 = relation_value[actionListIndex]  ← ★ 按连点下标
relation_type_idle(104)         → 待机号匹配 + relationCountTime 计时器延时
else                            → slot10 = parameterTargetValue
```
然后：
```lua
if target then slot12 = target
elseif |fixRelationParameter(slot10,data) - (value or startValue)| <= 0.01 then slot12 = fix(...)
else slot12,slot13 = Mathf.SmoothDamp(...)      -- 平滑追踪
```

## 审计目标
1. 四种 type 各有多少条？
2. `relation_value`（103 用的下标映射表）有多少、形态如何？
3. 前端目前实现了哪种？
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
src = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

TYPE_NAMES = {101: 'drag_x', 102: 'drag_y', 103: 'action_index', 104: 'idle'}

print('=' * 92)
print('relation_parameter 四种类型审计')
print('=' * 92)

rp = [r for r in rows if r.get('relation_parameter')]
print(f'\nrelation_parameter 非空: {len(rp)}/{len(rows)} 条')

c_type = collections.Counter()
items = []
for r in rp:
    rpobj = r.get('relation_parameter') or {}
    lst = rpobj.get('list') or []
    for it in lst:
        if not isinstance(it, dict):
            continue
        t = it.get('type')
        c_type[t] += 1
        items.append({'id': r.get('id'), 'param': r.get('parameter'),
                      'type': t, 'name': it.get('name'),
                      'relation_value': it.get('relation_value'),
                      'range': it.get('range'), 'mode': it.get('mode'),
                      'range_abs': it.get('range_abs'), 'drag_direct': it.get('drag_direct')})

print('\n【① type 分布】')
for t, n in sorted(c_type.items(), key=lambda x: -x[1]):
    print(f'  type={t} ({TYPE_NAMES.get(t, "?")})  {n} 条')

print('\n【② 各 type 的样例】')
seen = set()
for it in items:
    t = it['type']
    if t in seen:
        continue
    seen.add(t)
    print(f'\n  type={t} ({TYPE_NAMES.get(t, "?")})')
    print(f'    id={it["id"]} param={it["param"]!r} name={it["name"]!r}')
    print(f'    relation_value={json.dumps(it["relation_value"], ensure_ascii=False)[:200]}')
    print(f'    range={it["range"]} mode={it["mode"]} range_abs={it["range_abs"]} drag_direct={it["drag_direct"]}')

print('\n【③ relation_value 的形态（103 用的下标映射表）】')
rv = [it for it in items if it.get('relation_value')]
print(f'  含 relation_value 的: {len(rv)} 条')
c_len = collections.Counter(len(it['relation_value']) if isinstance(it['relation_value'], list) else -1
                            for it in rv)
print(f'  长度分布: {dict(c_len)}')
for it in rv[:6]:
    print(f'    {it["name"]!r} → {json.dumps(it["relation_value"], ensure_ascii=False)}')

print('\n' + '=' * 92)
print('【结论】')
print('=' * 92)
n103 = c_type.get(103, 0)
n104 = c_type.get(104, 0)
print(f'  type=103（按连点下标取值）: {n103} 条')
print(f'  type=104（待机计时器）    : {n104} 条')
print(f'  type=101/102（拖动位移）  : {c_type.get(101,0)} + {c_type.get(102,0)} 条')
print()
print('  前端现状（gallery_src/index.html）：')
print('    relation_type: 0 次  ← 四种类型**全未按类型分派**')
print('    relationActive / relationCountTime: 0 次  ← type=104 的计时器未实现')
print()
print('  ⇒ 前端只有「relation.map 轮转」（fireClickMany），那是 type=103 的**一部分**语义，')
print('     但没用 actionListIndex 做下标，而是自己维护 clickChainIndex。')
print('     对 type=101/102/104 完全没有实现。')
