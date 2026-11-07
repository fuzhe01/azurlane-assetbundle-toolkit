#!/usr/bin/env python3
"""S462 核实：那 4 个参数是否被动作曲线驱动。

## 为什么必须查
```
初始化 Override 写一次 core 之后：
  · 若该参数**不被任何曲线驱动** ⇒ 第一次 saveParameters() 会把它保存进快照 ⇒ 之后保住 ✅
  · 若被曲线驱动 ⇒ 第一帧 motionManager.update 就把它改了 ⇒ 初始化白做
⇒ 决定实现方式：只写一次 vs 每帧重申（P_BASE 层）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CN = os.path.join(ROOT, 'Output', 'gallery_v2', 'curve_nature.json')
CS = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_curve_sets.json')

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def main():
    cn = json.load(open(CN, encoding='utf-8'))
    cs = json.load(open(CS, encoding='utf-8'))

    print('=' * 78)
    print('S462 are the 4 start_value params driven by motion curves?')
    print('=' * 78)

    for model, param, sv in TARGETS:
        print('\n--- %s / %s (start_value=%s) ---' % (model, param, sv))

        # ① curve_nature：该参数在哪些组里出现、性质是什么
        nat = ((cn.get('models') or {}).get(model) or {})
        found = {}
        for g, params in nat.items():
            if isinstance(params, dict) and param in params:
                found[g] = params[param]
        print('  curve_nature 命中的组数: %d' % len(found))
        if found:
            import collections
            kinds = collections.Counter(found.values())
            print('    性质分布: %s' % dict(kinds))
            multi = [(g, k) for g, k in found.items() if k != 'const']
            print('    **非 const 的组**: %d %s' % (len(multi), multi[:5]))
        else:
            print('    ⇒ 不在 curve_nature ⇒ **不被曲线驱动**')

        # ② motion_curve_sets：该参数是否出现在曲线集里
        sets = ((cs.get(model) or {}))
        groups_with = [g for g, params in sets.items()
                       if isinstance(params, list) and param in params]
        print('  motion_curve_sets 命中的组数: %d %s'
              % (len(groups_with), groups_with[:6]))

        # ③ 判定
        driven = bool(groups_with) or bool(found)
        print('  ⇒ 结论: %s' % ('**被曲线驱动** ⇒ 需要每帧重申（P_BASE 层）'
                                if driven else '不被驱动 ⇒ 写一次即可'))
    return 0


if __name__ == '__main__':
    sys.exit(main())