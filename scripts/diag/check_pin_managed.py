#!/usr/bin/env python3
"""S461 核实：那 4 个「start_value != 0」的参数是否被 actionStatePins 管。

## 为什么要查（项目规则）
```
「写参数前若该参数可能被装扮pin管必须先撤pin」
⇒ 若它在 actionStatePins 里，stateApply 每帧会写 P_STATE 覆盖我的初始化
⇒ 那时必须先撤 pin，否则初始化无效
```
## 数据来源
```
ship_l2d_map.json 的 state_sets / state_sets_rel —— 前端 actionStatePins 由它派生
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
MC = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def main():
    mp = json.load(open(MAP, encoding='utf-8'))
    mc = json.load(open(MC, encoding='utf-8'))

    print('=' * 78)
    print('S461 are the 4 start_value params managed by actionStatePins?')
    print('=' * 78)

    for model, param, sv in TARGETS:
        print('\n--- %s / %s (start_value=%s) ---' % (model, param, sv))

        # ① ship_l2d_map 里该行的 state_sets
        rows = mp.get(model) or []
        hit = [r for r in rows if str(r.get('id') or '').startswith('')
               and (str(r.get('param') or '') == param
                    or str(r.get('parameter') or '') == param
                    or str(r.get('action') or '') == param)]
        print('  该行在 ship_l2d_map: %d 条' % len(hit))
        for r in hit[:2]:
            ss = r.get('state_sets')
            if ss:
                print('    state_sets 含该参数: %s' % (param in ss))
                print('    state_sets: %s' % json.dumps(ss, ensure_ascii=False)[:120])
            else:
                print('    state_sets: 无')

        # ② motion_chain 里该模型的 state_sets
        m = (mc.get('models') or {}).get(model) or {}
        ss2 = m.get('state_sets') or {}
        if isinstance(ss2, dict) and param in ss2:
            print('  motion_chain.state_sets[%s] = %s  ⇒ **会被 stateApply 每帧重申**' %
                  (param, ss2[param]))
        else:
            print('  motion_chain.state_sets 不含该参数')

        # ③ 该参数是否出现在任何 state_sets 的值里
        found = []
        if isinstance(ss2, dict):
            for k, v in ss2.items():
                if isinstance(v, dict) and param in v:
                    found.append((k, v[param]))
        if found:
            print('  ⇒ **该参数被这些动作组的 state_sets 管**: %s' % found[:4])
            print('     ⚠️ 写入前必须撤 pin')
        else:
            print('  ⇒ 未被任何 state_sets 管 ⇒ 直接写即可')
    return 0


if __name__ == '__main__':
    sys.exit(main())