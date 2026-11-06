#!/usr/bin/env python3
"""§359 诊断：`state_sets` 行的「目标参数」到底是 `param` 还是 `action`。

## 冲突的两条历史结论（前端注释里互相矛盾）
```
§292（第一次修）：`e.param` → `e.action`（仅当 param_was_action 为真）→ 跳过
§295（第二次修）：**目标参数只能是 `e.param`**，`e.action` 是动作名，回退会产出
                 `pins['touch_drag9']=1` 这类「写不存在的参数」
```

## 实测反例（suweiaitongmeng_3 / touch_idle18）
```
{"param": null, "action": "touch_drag2", "param_was_action": true,
 "state_sets": {"touch_drag6":0, "touch_idle16":1, "touch_idle17":1, "touch_idle18":1,
                "touch_idle19":1}}
源数据 id=70502234：parameter='touch_drag2'、change=[[2,["touch_drag6"],0],
                    [2,["touch_idle16","touch_idle17","touch_idle18","touch_idle19"],1]]
⇒ 真源语义：**动作 touch_idle18 播放时把参数 `touch_drag2` 设为 1**
⇒ 目标参数就是 `touch_drag2`，而它现在在 `action` 字段里！
⇒ §295 的「只能用 e.param」在这类行上**是错的**
```

## 本脚本要判定
```
① `touch_drag2` 是不是**参数名**（∈ moc3）——若是我，则 §292 的回退才对
② §295 担心的「动作名被当参数名」在哪些行真实发生（`action` ∉ moc3 的情况）
③ 据此给出「回退条件」的正确写法
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')


def main():
    mp = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    sm = json.load(open(os.path.join(G, 'ship_l2d_map.json'), encoding='utf-8'))

    # 全库：所有「param 为空、带 state_sets、有 action」的行
    n_param = n_action_in_moc3 = n_action_not_in_moc3 = 0
    samples_ok, samples_bad = [], []
    for model, rows in sm.items():
        own = set(mp.get(model) or [])
        for r in rows:
            if not isinstance(r, dict):
                continue
            if r.get('state_sets') is None:
                continue
            if r.get('param'):
                n_param += 1
                continue
            act = r.get('action')
            if not act:
                continue
            if str(act) in own:
                n_action_in_moc3 += 1
                if len(samples_ok) < 5:
                    samples_ok.append((model, act, list((r.get('state_sets') or {}).items())[:2]))
            else:
                n_action_not_in_moc3 += 1
                if len(samples_bad) < 5:
                    samples_bad.append((model, act, list((r.get('state_sets') or {}).items())[:2]))

    print('=== 全库带 state_sets 的行分类 ===')
    print(f'  param 有值                    : {n_param}')
    print(f'  param 空 + action ∈ moc3（可救）: {n_action_in_moc3}')
    print(f'  param 空 + action ∉ moc3（不可救）: {n_action_not_in_moc3}')
    print()
    print('  可救样本（action 确实是参数名）:')
    for s in samples_ok:
        print(f'    {s[0]:24s} action={s[1]:14s} ss={s[2]}')
    print()
    print('  不可救样本（action 是动作名，不能当参数）:')
    for s in samples_bad:
        print(f'    {s[0]:24s} action={s[1]:14s} ss={s[2]}')

    # 直接回答关键问题
    print('\n=== 关键判定：touch_drag2 是参数名吗 ===')
    own = set(mp.get('suweiaitongmeng_3') or [])
    print(f'  suweiaitongmeng_3 moc3 参数数 {len(own)}')
    print(f'  touch_drag2 ∈ moc3: {("touch_drag2" in own)}')
    print(f'  touch_drag9 ∈ moc3: {("touch_drag9" in own)}  ← §295 担心的那个')

    print('\n=== 结论 ===')
    if n_action_in_moc3 and n_action_not_in_moc3:
        print('  两条历史结论都只对一半：')
        print('  · §295 对的部分：`action` 不一定是参数名（有 %d 行确实是动作名）' % n_action_not_in_moc3)
        print('  · §292 对的部分：`action` **有时确实是参数名**（%d 行，如 touch_drag2）' % n_action_in_moc3)
        print('  ⇒ 正确判据 = **回退条件改成「action ∈ moc3 参数表」**，而不是「param_was_action 为真」')
    elif n_action_in_moc3:
        print('  ⇒ §292 的回退是对的（action 基本都能当参数名）')
    else:
        print('  ⇒ §295 是对的（action 都不是参数名）')
    return 0


if __name__ == '__main__':
    sys.exit(main())