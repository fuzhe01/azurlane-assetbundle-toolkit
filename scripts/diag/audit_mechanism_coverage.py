#!/usr/bin/env python3
"""全局覆盖度审计：每个机制在**全库模型**上的实际覆盖率。

## 用户要求
「此前以及以后所有对 ougen_8 模型的修改都应该提高到全局，
 让被解决的问题不在其它地方复现。」

⇒ 需要一张**机制 × 覆盖率**表：每个机制在多少个模型上真正生效，
   以及未生效的那些**是真源没有该数据**，还是**我们的实现没覆盖到**。

## 判据
对每个机制，用产物数据算「有多少模型具备该机制的数据」，
再与「代码里是否无条件生效」对照。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')

prod = json.load(open(os.path.join(G, 'ship_l2d_map.json'), encoding='utf-8'))
cp = json.load(open(os.path.join(G, 'costume_params.json'), encoding='utf-8'))
pd = json.load(open(os.path.join(G, 'param_drawables.json'), encoding='utf-8'))
ho = json.load(open(os.path.join(G, 'hitarea_order.json'), encoding='utf-8'))

models = sorted(set(prod) | set(cp) | set(pd) | set(ho))
print('=' * 96)
print(f'全库模型 {len(models)} 个')
print('=' * 96)

def has(mk, fn):
    try:
        return bool(fn(mk))
    except Exception:
        return False

# 每个机制：数据存在性
MECH = []

MECH.append((
    'hitarea_order（真源 Raycastables 顺序）',
    lambda mk: ho.get(mk),
    'hitarea_order.json 里该模型有序表',
))
MECH.append((
    'costume_params（装扮参数表）',
    lambda mk: cp.get(mk),
    'costume_params.json 里该模型有条目',
))
MECH.append((
    'param_drawables（参数→驱动件映射）',
    lambda mk: pd.get(mk),
    'param_drawables.json 里有映射',
))
MECH.append((
    'listener_data / state_sets（三类触发键）',
    lambda mk: any(isinstance(r, dict) and r.get('state_sets')
                   for r in (prod.get(mk) or [])),
    '至少一行带 state_sets',
))
MECH.append((
    'action_trigger.type=7（DRAG_LISTENER_EVENT）',
    lambda mk: any(isinstance(r, dict) and (r.get('at') or {}).get('type') == 7
                   for r in (prod.get(mk) or [])),
    '至少一行是 type7',
))
MECH.append((
    'focus=1（checkClickAction 四态机）',
    lambda mk: any(isinstance(r, dict) and r.get('focus') for r in (prod.get(mk) or [])),
    '至少一行带 focus',
))
MECH.append((
    'down=1（按下即播）',
    lambda mk: any(isinstance(r, dict) and r.get('down') for r in (prod.get(mk) or [])),
    '至少一行带 down',
))
MECH.append((
    'ignore_action（拖动门控）',
    lambda mk: any(isinstance(r, dict) and r.get('ignore_action') is not None
                   for r in (prod.get(mk) or [])),
    '至少一行带 ignore_action',
))
MECH.append((
    'revert_idle_index（待机回落）',
    lambda mk: any(isinstance(r, dict) and r.get('revert_idle_index') is not None
                   for r in (prod.get(mk) or [])),
    '至少一行带 revert_idle_index',
))
MECH.append((
    'relation（drag_x/drag_y/action_index/idle）',
    lambda mk: any(isinstance(r, dict) and r.get('relation') for r in (prod.get(mk) or [])),
    '至少一行带 relation',
))
MECH.append((
    'parts_data（部件拖动吸附）',
    lambda mk: any(isinstance(r, dict) and r.get('parts_data') for r in (prod.get(mk) or [])),
    '至少一行带 parts_data',
))
MECH.append((
    'state_type=2（区名触发）',
    lambda mk: any(isinstance(r, dict) and r.get('state_type') == 2
                   for r in (prod.get(mk) or [])),
    '至少一行 listener type=2',
))
MECH.append((
    'state_type=3（idle 号触发）',
    lambda mk: any(isinstance(r, dict) and r.get('state_type') == 3
                   for r in (prod.get(mk) or [])),
    '至少一行 listener type=3',
))

print(f'\n  {"机制":<46}{"覆盖模型":<10}{"占比"}')
print('  ' + '-' * 74)
rows = []
for name, fn, _note in MECH:
    n = sum(1 for mk in models if has(mk, fn))
    pct = n / len(models) * 100 if models else 0
    rows.append((name, n, pct))
    print(f'  {name:<46}{n:<10}{pct:.1f}%')

print()
print('=' * 96)
print('【判读】')
print('=' * 96)
print('''  ⚠️ 覆盖 <100% 不一定是缺陷 —— **很多机制真源本身只在部分模型有数据**
     （例如 `listener_data` 全库只有 60 行 / 22 个模型）。
  ⇒ 真正要查的是：**代码里是否对该机制做了「只在某模型生效」的分支**。
     若代码无条件读取这些表，那覆盖率 =「数据覆盖率」，是正确的。
     若代码里写了模型名判断，那才是 ougen_8 特例，必须全局化。
''')
