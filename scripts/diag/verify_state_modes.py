#!/usr/bin/env python3
"""S832 样本验证：给 `state_sets` 补 `state_modes` 后，逐字段比对旧产物，证明只增不改。

## 背景（S830/S831 实测确认的两个根因）
```
根因 1 导出丢 mode：`state_sets` 只存 change 的原始 val，
       而前端把它当**绝对值**用；真源 mode=1 是 `parameterTargetValue + val`（相对）。
       全库 change 条目 106 条，mode=1 占 35 条（33.0%）⇒ 这批语义全错。
根因 2 每帧重申：`_truthStateFor` 把 state_sets 的原始值（如 -1）每帧 put（P_STATE=30），
       压过 `_listenerApplyFor` 算对的 1 ⇒ 轨迹被钳到 range 下界 0。
```

## 本脚本只做一件事：**证明补字段没有破坏任何既有字段**
```
① 模型数、行数完全一致
② 逐 (模型, 行序) 比对：除新增 `state_modes` 外**零差异**
③ 新增 `state_modes` 的行数 == 预期（有 mode=1/2 混合的行）
④ 抽样打印 3 个目标模型的 state_sets / state_modes，人工可核
```

## 判据
```
差异只允许出现在「新增 state_modes」这一项上；出现任何 lost/changed ⇒ 退出码 3
```

用法：py -3 scripts/diag/verify_state_modes.py
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

OLD = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

SAMPLE_MODELS = ['yuanchou_3', 'nabulesi_2', 'beilaosenlin_2', 'tianlangxing_5',
                 'ougen_8', 'ankeleiqi_4']


def main():
    if not os.path.isfile(OLD):
        print('缺旧产物：%s' % OLD)
        return 2
    old = json.load(open(OLD, encoding='utf-8'))

    import build_ship_l2d_map as B
    new, unmapped = B.build()

    print('模型数  旧=%d 新=%d %s'
          % (len(old), len(new), 'OK' if len(old) == len(new) else '✗ 不一致'))
    if len(old) != len(new):
        print('模型集合差异: 仅旧=%s 仅新=%s'
              % (sorted(set(old) - set(new))[:6], sorted(set(new) - set(old))[:6]))
        return 3

    lost_total, changed_total, added_modes, row_diff = [], [], 0, []
    tot_rows = 0
    for m in old:
        ro, rn = old[m], new.get(m) or []
        if len(ro) != len(rn):
            row_diff.append((m, len(ro), len(rn)))
            continue
        for i, (a, b) in enumerate(zip(ro, rn)):
            tot_rows += 1
            ka, kb = set(a), set(b)
            only_old = ka - kb
            only_new = kb - ka
            if only_old:
                lost_total.append((m, i, sorted(only_old)))
            if only_new - {'state_modes'}:
                lost_total.append((m, i, ['UNEXPECTED_ADD:' + x for x in sorted(only_new - {'state_modes'})]))
            if 'state_modes' in only_new:
                added_modes += 1
            # 共有键逐字段比
            for k in (ka & kb):
                if a[k] != b[k]:
                    changed_total.append((m, i, k, a[k], b[k]))

    print('总行数  %d' % tot_rows)
    print('行数不一致的模型: %d %s' % (len(row_diff), row_diff[:5]))
    print('丢字段          : %d' % len(lost_total))
    print('改值字段        : %d' % len(changed_total))
    print('新增 state_modes: %d 行' % added_modes)
    if lost_total:
        print('  丢字段样例: %s' % lost_total[:5])
    if changed_total:
        print('  改值样例  : %s' % changed_total[:5])

    print('\n' + '=' * 78)
    print('抽样（人工核对 state_sets 与 state_modes 是否一一对应）')
    print('=' * 78)
    for m in SAMPLE_MODELS:
        for r in (new.get(m) or []):
            if not r.get('state_sets'):
                continue
            print('  %-16s param=%-14r' % (m, r.get('param')))
            print('     state_sets =%s' % json.dumps(r['state_sets'], ensure_ascii=False)[:110])
            print('     state_modes=%s' % json.dumps(r.get('state_modes'), ensure_ascii=False)[:110])

    ok = (not row_diff) and (not lost_total) and (not changed_total) and added_modes > 0
    print('\n' + '=' * 78)
    if ok:
        print('✅ 判据通过：只新增 state_modes，既有字段零丢失零改值（%d 行获益）' % added_modes)
        print('   未映射 skin: %d 个' % len(unmapped))
        return 0
    print('❌ 判据不通过：见上方 lost/changed/row_diff')
    return 3


if __name__ == '__main__':
    sys.exit(main())
