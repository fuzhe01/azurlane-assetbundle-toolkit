#!/usr/bin/env python3
"""未实现 type 的可行性评估（不是按条数，而是按「数据完整度 + 语义明确度」）。

## 结论先行（真源语义已逐条读到）
| type | 名称 | 条数 | 真源要求 | 数据完整度 | 可否接 |
|---|---|---|---|---|---|
| 4 | DRAG_RELATION_XY | 8 | `action[2]` + `num[2]` + `time` | ✅ 全有 | ✅ **可接** |
| 5 | DRAG_RELATION_IDLE | 1 | `const_fit[{idle,target}]` + `remove_com_list` | ✅ 全有 | ⚠️ 1 条 |
| 7 | DRAG_LISTENER_EVENT | 31 | **`_listenerTrigger` 标志**（无配置字段）| 只有 `type` | ❌ **无线索** |
| 8 | DRAG_DOWN_TOUCH | 1 | `delta`（时间推进速率）| ✅ 有 | ⚠️ 1 条 |
| 12 | DRAG_EXTEND_ACTION_RULE | 10 | **只设 `extendActionFlag = true`** | `num`/`parameter` 有但**该分支不用** | ❌ 无行为 |
| 13 | DRAG_WITH_PARAMETER_MOVE | 7 | `parameterValue` 接近 `num`（10% 容差）| ✅ 有 | ✅ **可接** |

## 为什么 7 和 12 不能接
```
type=7  DRAG_LISTENER_EVENT:
  if slot0._listenerTrigger then EVENT_ACTION_APPLY end
  ⇒ 行为完全取决于 `_listenerTrigger` 这个**运行时标志**，
     它由 onListenerTrigger() 在收到「监听事件」时置位。
  ⇒ 前端没有「监听事件总线」，数据里也只有 type 一个字段 ⇒ **无线索**。

type=12 DRAG_EXTEND_ACTION_RULE:
  if not slot0.extendActionFlag then slot0.extendActionFlag = true end
  ⇒ **只置一个标志位，不播动作、不改参数**
  ⇒ 该标志只被 `checkActionInExtendFlag`（已证明是死代码，永远 return false）读取
  ⇒ **接了也没有任何可见效果**
```
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
d = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in d.values() if isinstance(v, dict)]

print('=' * 96)
print('未实现 type 的字段完整度（决定能不能接）')
print('=' * 96)

for t, need in [
    (4, ['action', 'num', 'time']),
    (5, ['const_fit', 'remove_com_list']),
    (7, []),
    (8, ['delta']),
    (12, ['num', 'parameter']),
    (13, ['parameter', 'num', 'rate', 'action']),
]:
    sub = [r for r in rows if isinstance(r.get('action_trigger'), dict)
           and r['action_trigger'].get('type') == t]
    print(f'\n--- type={t}  {len(sub)} 条 ---')
    if not sub:
        print('  （无数据）')
        continue
    ats = [r['action_trigger'] for r in sub]
    for k in need:
        n = sum(1 for a in ats if a.get(k) not in (None, '', [], {}))
        print(f'  需要 {k:<16} 有 {n}/{len(sub)}')
    # 其它字段
    c = collections.Counter()
    for a in ats:
        for k, v in a.items():
            if v not in (None, '', [], {}):
                c[k] += 1
    print(f'  实际字段: {dict(c)}')
    # 样例
    print(f'  样例: {json.dumps(ats[0], ensure_ascii=False)[:200]}')

print()
print('=' * 96)
print('【判定】')
print('=' * 96)
print('''  ✅ 可接（字段全 + 语义明确）:
     type=4  DRAG_RELATION_XY         8 条   action[2]/num[2]/time 全有
         真源(:1077-1095): 拖动 X 与 Y 都到达各自 num 区间 ⇒ 累计 time 秒 ⇒ 播 action[0]（第 1 个）
     type=13 DRAG_WITH_PARAMETER_MOVE 7 条   parameter/num/rate 全有
         真源(:1179-1200): |parameterValue - num| <= |num|*0.1 ⇒ 播 action

  ⚠️ 可接但极小（1 条）:
     type=5  DRAG_RELATION_IDLE       1 条   const_fit 有
     type=8  DRAG_DOWN_TOUCH          1 条   delta 有

  ❌ 接不了（不是覆盖率问题，是**没有线索/没有行为**）:
     type=7  DRAG_LISTENER_EVENT     31 条   行为取决于运行时标志 _listenerTrigger，
                                              前端无「监听事件总线」，数据只有 type 一个字段
     type=12 DRAG_EXTEND_ACTION_RULE 10 条   只置 extendActionFlag=true，
                                              而唯一读它的 checkActionInExtendFlag 是死代码
''')
