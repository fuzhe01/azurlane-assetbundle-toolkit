#!/usr/bin/env python3
"""查「输入参数不同 ⇒ 播不同动作」的真源机制覆盖率。

## 四个候选机制（live2ddrag.lua 的 type 分派）
| type | 名称 | 机制 |
|---|---|---|
| 11 | DRAG_CLICK_RANGE | 参数值落在 `[range[0], range[1])` 才播 |
| 9 | DRAG_CLICK_PARAMETER | `|cur - 期望| <= 0.05` 才播 |
| 6 | DRAG_CLICK_MANY | `action_list` 按下标轮转（下标持久化）|
| 1 | DRAG_TIME_ACTION | 参数接近 `num`（25% 容差）持续 `time` 才播 |

## 判据
哪个机制「同一点击、不同参数状态 ⇒ 不同动作」 ⇒ 就是用户要求实现的那个。
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
src = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

print('=' * 94)
print('「参数状态决定播哪个动作」四机制覆盖率')
print('=' * 94)
print(f'总条目 {len(rows)}\n')

TYPE_NAMES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}

# ① action_list
al = [r for r in rows
      if isinstance(r.get('action_trigger'), dict) and r['action_trigger'].get('action_list')]
print(f'【① action_list（type=6 轮转 / 其它也带）】{len(al)} 条')
c = collections.Counter(r['action_trigger'].get('type') for r in al)
print(f'  type 分布: {dict(c)}')
for r in al[:5]:
    at = r['action_trigger']
    lst = at.get('action_list')
    print(f'    id={r.get("id")} type={at.get("type")} 长度={len(lst) if isinstance(lst,list) else "?"}')
    if isinstance(lst, list):
        for i, it in enumerate(lst[:4]):
            print(f'      [{i}] {json.dumps(it, ensure_ascii=False)[:130]}')

# ② parameter_range（type=10 用）
pr = [r for r in rows
      if isinstance(r.get('action_trigger'), dict) and r['action_trigger'].get('parameter_range')]
print(f'\n【② parameter_range（type=10 用）】{len(pr)} 条')
for r in pr[:5]:
    at = r['action_trigger']
    print(f'    id={r.get("id")} type={at.get("type")} '
          f'parameter_range={json.dumps(at.get("parameter_range"), ensure_ascii=False)}')

# ③ num（type=1 用）
num = [r for r in rows
       if isinstance(r.get('action_trigger'), dict) and r['action_trigger'].get('num') is not None]
print(f'\n【③ num（type=1 用，参数接近才播）】{len(num)} 条')
c3 = collections.Counter(r['action_trigger'].get('type') for r in num)
print(f'  type 分布: {dict(c3)}')
for r in num[:5]:
    at = r['action_trigger']
    print(f'    id={r.get("id")} type={at.get("type")} num={at.get("num")} '
          f'time={at.get("time")}')

# ④ parameter（type=9/11 用）
pm = [r for r in rows
      if isinstance(r.get('action_trigger'), dict) and r.get('action_trigger').get('parameter')]
print(f'\n【④ actionTrigger.parameter（type=9/11 用）】{len(pm)} 条')
c4 = collections.Counter(r['action_trigger'].get('type') for r in pm)
print(f'  type 分布: {dict(c4)}')
for r in pm[:5]:
    at = r['action_trigger']
    print(f'    id={r.get("id")} type={at.get("type")} parameter={at.get("parameter")!r} '
          f'range={at.get("range")}')

# ⑤ 各 type 总数
print('\n' + '=' * 94)
print('⑤ 各 type 总数（判断哪个是主流）')
print('=' * 94)
ct = collections.Counter()
for r in rows:
    at = r.get('action_trigger')
    ct[at.get('type') if isinstance(at, dict) else None] += 1
for t, n in sorted(ct.items(), key=lambda x: (x[0] is None, x[0] or 0)):
    nm = TYPE_NAMES.get(t, '(无)')
    mark = ' ★参数敏感' if t in (1, 9, 11) else ''
    print(f'  type={t!s:<5} {nm:<26} {n:>5} 条{mark}')

print('\n' + '=' * 94)
print('【结论】')
print('=' * 94)
n_sensitive = sum(ct.get(t, 0) for t in (1, 9, 11))
n_rotate = len(al)
print(f'  参数敏感（type 1/9/11）: {n_sensitive} 条')
print(f'  action_list 轮转: {n_rotate} 条')
print()
print('  ⇒ 两种不同的「参数状态影响播放」机制：')
print('     A. 参数敏感：值落在区间/接近目标才播（type 1/9/11）')
print('     B. 轮转：同一区连点按 action_list 下标依次播（type 6，下标持久化）')
print('     ⇒ B 的「上一次播到第几个」也是一种「输入状态」')
