#!/usr/bin/env python3
"""action_trigger 16 种 type：真源语义 vs 前端覆盖（完整对照表）。

## type 常量（`live2d.lua:31-46`）
```
 1 DRAG_TIME_ACTION          9 DRAG_CLICK_PARAMETER
 2 DRAG_CLICK_ACTION        10 DRAG_ANIMATION_PLAY
 3 DRAG_DOWN_ACTION         11 DRAG_CLICK_RANGE
 4 DRAG_RELATION_XY         12 DRAG_EXTEND_ACTION_RULE
 5 DRAG_RELATION_IDLE       13 DRAG_WITH_PARAMETER_MOVE
 6 DRAG_CLICK_MANY          14 DRAG_MOVE_DOWN_UP
 7 DRAG_LISTENER_EVENT      15 DRAG_GAME_XIAQI
 8 DRAG_DOWN_TOUCH          16 DRAG_GAME_XIAQI_RESULT
```

## 判据
对每种 type：
1. 源表条数（覆盖率）
2. 前端 `fireTrigger` / `actionFor` 里是否有分支
3. **真源里这个 type 需要什么字段**（决定能不能接）
"""
import collections
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

NAMES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}

# 前端已实现的 type（从代码里确认的行号）
IMPL = {
    1: 'L5215 (fireTrigger)',
    2: '兜底分支（有 action 就播）+ kind=circle',
    3: 'L5252 (fireTrigger)',
    6: 'L5261 (fireTrigger / fireClickMany)',
    9: 'L5197 (fireTrigger)',
    10: 'L5234+L5263 (fireTrigger)',
    11: 'L5174 (fireTrigger)',
    13: 'type13 分支（本轮接入，双向验收过）',
}
# 裁定「接不了」（§240 已写明理由，非覆盖率问题）
NOPE = {
    4: 'offsetDragX/Y 取不到（点击交互无位移）',
    7: '数据只有 {type:7}，无 _listenerTrigger 线索',
    12: '只置 extendActionFlag，无可观测行为',
}

def main():
    d = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
    rows = [v for v in d.values() if isinstance(v, dict)]

    cnt = collections.Counter()
    fields = collections.defaultdict(collections.Counter)
    for r in rows:
        at = r.get('action_trigger')
        if not isinstance(at, dict):
            continue
        t = at.get('type')
        cnt[t] += 1
        for k, v in at.items():
            if v not in (None, '', [], {}):
                fields[t][k] += 1

    print('=' * 100)
    print('action_trigger 16 种 type：真源语义 × 前端覆盖 × 所需字段')
    print('=' * 100)
    print(f'\n{"type":<6}{"名称":<28}{"条数":>7}{"前端":<26}所需字段（真源非空）')
    print('-' * 100)

    tot = sum(v for k, v in cnt.items() if isinstance(k, int))
    for t in range(1, 17):
        n = cnt.get(t, 0)
        name = NAMES.get(t, '?')
        impl = IMPL.get(t, '❌ 未接')
        flds = fields.get(t) or {}
        top = ', '.join(f'{k}({v})' for k, v in
                        sorted(flds.items(), key=lambda x: -x[1])[:4]) or '—'
        print(f'{t:<6}{name:<28}{n:>7}  {impl:<26}{top[:44]}')

    print('\n' + '=' * 100)
    print('【汇总】')
    print('=' * 100)
    print(f'  有 action_trigger 的: {tot} 条')
    print(f'  没有 action_trigger: {len(rows) - tot} 条')
    print()
    unim = [(t, cnt.get(t, 0)) for t in range(1, 17) if t not in IMPL]
    unim_n = sum(n for _, n in unim)
    print(f'  已实现 {len(IMPL)} 种，覆盖 {tot - unim_n} 条（{(tot-unim_n)/tot*100:.1f}%）')
    print(f'  未实现 {len(unim)} 种，覆盖 {unim_n} 条（{unim_n/tot*100:.1f}%）')
    print()
    print('  未实现的（按条数排序）:')
    for t, n in sorted(unim, key=lambda x: -x[1]):
        print(f'    type={t:<3}{NAMES.get(t):<28}{n:>4} 条')


if __name__ == '__main__':
    sys.exit(main())
