"""at 子键消融普查：**数据结构层**先定清单，再挑代表模型做行为消融。

## 为什么分两层
行为消融一次只能测一个模型的一组点（~2 分钟）。全库 264 模型 × 25 子键不可行。
⇒ 第一层用**离线数据枚举**得到「每个子键在哪些模型出现」；
  第二层对**每个子键挑一个含它的代表模型**做行为消融（真判据）。

## 第一层产出
at 子键 → 条目数 / 模型数 / 代表模型（条目最多的那个）
"""
import json
import os
from collections import Counter, defaultdict

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                  'ship_l2d_map.json'), encoding='utf-8'))

cnt = Counter()
per_model = defaultdict(Counter)

for m, rows in MAP.items():
    for r in rows or []:
        at = r.get('at')
        if not isinstance(at, dict):
            continue
        for k in at:
            cnt[k] += 1
            per_model[k][m] += 1

print('=' * 78)
print('at 子键清单（离线枚举，作为行为消融的取样依据）')
print('=' * 78)
print('  %-18s %6s %5s   %s' % ('at 子键', '条目', '模型', '代表模型（条目最多）'))
plan = {}
for k, n in sorted(cnt.items(), key=lambda x: -x[1]):
    top = per_model[k].most_common(1)[0]
    plan[k] = top[0]
    print('  %-18s %6d %5d   %-24s (%d 条)' % (k, n, len(per_model[k]), top[0], top[1]))

print()
print('=' * 78)
print('行为消融取样计划（每子键一个代表模型）')
print('=' * 78)
for k, m in plan.items():
    print('  at.%-16s → %s' % (k, m))

out = os.path.join(ROOT, '.diag', 'at_ablation_plan.json')
json.dump(plan, open(out, 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1, sort_keys=True)
print()
print('  已写 %s（%d 条）' % (out, len(plan)))
