#!/usr/bin/env python3
"""核实 `parameter` 被判成「动作组名」的 override 判据是否过宽。

## 背景
`build_ship_l2d_map.py:116-123`：
```python
pname0 = row.get('parameter')
if isinstance(pname0, str) and pname0 and pname0 != 'empty':
    grp = (globals().get('_MOTION_GROUPS') or set())
    if pname0 in grp:
        extra['action'] = pname0
        extra['param_was_action'] = True
        extra['_kind_override'] = 'action'
```
判据 = 「`parameter` 值恰好等于该模型某个动作组名」。

## 问题（用户实测暴露）
`wuqi_3` 真源：
```
TouchDrag1 → parameter='touch_drag1', action_trigger={"circle":true,"target":1,"type":2}
```
真源明确写 **`circle=true`** = **参数区**（点按切档）。
而 `wuqi_3` 恰好**也有一个叫 `touch_drag1` 的动作组**（motion 目录里有 touch_drag1.motion3.json）
⇒ `pname0 in grp` 成立 ⇒ **被误判成动作区** ⇒ 从装扮参数表里消失。

旧产物（4-11 03:11）里有 9 条 `wuqi_3` 装扮参数（`眼镜`/`丝袜有无L`/`高跟鞋R`…），
现在全没了 ⇒ **这就是「点了没反应」的另一类成因**。

## 判据
```
真源 `action_trigger.circle == true` 且 `type == 2` ⇒ **明确是参数区**
    ⇒ 无论 parameter 是否与某动作组同名，都**不该** override 成 action
真正该 override 的形态是：
    `action_trigger` 里**没有** circle 标记（或为空字符串），但 parameter 等于动作组名
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                      encoding='utf-8'))

id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

# 每个模型的动作组名（从 motion 目录）
l2d_root = os.path.join(ROOT, 'Output', 'Live2D')
groups_by_model = {}
for m in os.listdir(l2d_root):
    md = os.path.join(l2d_root, m, 'motion')
    if not os.path.isdir(md):
        continue
    groups_by_model[m] = set(
        f.replace('.motion3.json', '') for f in os.listdir(md)
        if f.endswith('.motion3.json'))

print('=' * 92)
print('① 全库：parameter 等于动作组名、且真源 circle=true 的行（= 被误判的）')
print('=' * 92)

rows = [r for r in src.values() if isinstance(r, dict)]
bad = []
good = []
for r in rows:
    m = id2p.get(r.get('ship_skin_id'))
    if not m or m not in groups_by_model:
        continue
    p = r.get('parameter')
    if not isinstance(p, str) or not p or p == 'empty':
        continue
    at = r.get('action_trigger')
    circle = isinstance(at, dict) and at.get('circle') is True
    if p not in groups_by_model[m]:
        continue
    if circle:
        bad.append((m, r.get('draw_able_name'), p, at))
    else:
        good.append((m, r.get('draw_able_name'), p, at))

print(f'  ✗ **被误判**（circle=true 但 parameter 撞动作组名）: {len(bad)} 行')
models_bad = sorted(set(x[0] for x in bad))
print(f'    涉及 {len(models_bad)} 个模型: {models_bad}')
print()
for x in bad[:12]:
    print(f'    {x[0]:<20} draw={str(x[1]):<16} param={x[2]:<16} at={json.dumps(x[3], ensure_ascii=False)}')

print()
print(f'  ✅ 真正该 override（无 circle 标记）: {len(good)} 行')
for x in good[:6]:
    print(f'    {x[0]:<20} draw={str(x[1]):<16} param={x[2]:<16} at={json.dumps(x[3], ensure_ascii=False)[:60]}')

print()
print('=' * 92)
print('② 当前产物里这些行被导成了什么 kind')
print('=' * 92)
for x in bad[:8]:
    m, draw, p, _at = x
    rs = [r for r in (prod.get(m) or []) if isinstance(r, dict)
          and str(r.get('draw')) == str(draw)]
    if rs:
        r = rs[0]
        print(f'  {m:<20} draw={str(draw):<16} → kind={r.get("kind"):<8} '
              f'param={r.get("param")!r} param_was_action={r.get("param_was_action")}')
    else:
        print(f'  {m:<20} draw={str(draw):<16} → 产物里查不到')

print()
print('=' * 92)
print('【结论】')
print('=' * 92)
print(f'''  · {len(bad)} 行被误判成动作区 ⇒ 它们的装扮参数**从 costume_params 里消失**
  · 修法：override 判据加一个前置条件 —— **真源 `circle == true` 时不 override**
    （circle 是游戏自己标明的「这一区是参数切档」，优先级高于「parameter 撞名动作组」）
  · 影响模型: {models_bad}
''')
