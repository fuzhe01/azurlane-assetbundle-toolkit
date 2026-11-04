#!/usr/bin/env python3
"""A 阶段前置核查：`ship_l2d_tips` 到底覆盖多少模型？值不值得接。

## 背景
l2dboundsui.lua 的显示判据依赖 `ship_l2d_tips`：
```lua
slot0._tipConfig = pg.ship_l2d_tips[slot2]        -- SetData 时传进来的 id
slot0._tipsIdleBlackList = slot0._tipConfig.idle_black_list
slot0._tipsAnimWhiteList = slot0._tipConfig.anim_white_list
```
⇒ 没有 tips 配置的模型，这套「显示/筛选」完全不生效。

## 要回答
1. `ship_l2d_tips` 有几条？（已知 3 条）
2. 这两条 id 对应**哪些皮肤/模型**？（用 `ship_l2d_id` 反查，或用 tips 的 key 反查）
3. 若覆盖率极低（<10%）⇒ **不值得接**（收益太小，风险是引入新分支）
4. 若 id 是 `ship_l2d_tips[N]` 而 N 是 ship_l2d 表的主键 → 需按 `ship_l2d.id` 反查

## 判据（三条，缺一即"不接"）
- 覆盖模型数 >= 10% 才值得做
- 必须有可靠的反查链（tips id → ship_l2d 行 → skin → painting）
- 必须能确认 `anim_white_list` 的语义（否则接错方向）

用法:
  py -3 scripts/diag/a_tips_coverage.py
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHARECFG = r'D:\AzurLaneData\CN\ShareCfg'


def main():
    # tips
    with open(os.path.join(SHARECFG, 'ship_l2d_tips.json'), encoding='utf-8') as f:
        tips = json.load(f)
    print('=' * 88)
    print('A 阶段前置：ship_l2d_tips 覆盖率核查')
    print('=' * 88)
    print(f'\n【1】ship_l2d_tips 条目 {len(tips)} 个')
    ids = [k for k in tips if k != 'all']
    print(f'  非 all 的 id: {ids}')

    # ship_l2d 表
    with open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8') as f:
        l2d = json.load(f)
    rows = [v for v in l2d.values() if isinstance(v, dict)]
    print(f'\n【2】ship_l2d 表 {len(rows)} 行')

    # 反查链 A：tips id 是否等于 ship_l2d 某行的 id
    l2d_id_set = {v.get('id') for v in rows if v.get('id') is not None}
    hitA = {tid for tid in ids if int(tid) in l2d_id_set}
    print(f'  反查链 A（tips id == ship_l2d.id）: 命中 {len(hitA)} / {len(ids)}')

    # 若是，看这些行对应哪个 skin
    if hitA:
        skin_of = {}
        for v in rows:
            if v.get('id') in {int(t) for t in hitA}:
                skin_of[v.get('id')] = v.get('ship_skin_id')
        print(f'  对应 ship_skin_id: {sorted(set(skin_of.values()))}')

    # 反查链 B：ship_l2d_tips 的 id 是否出现在 skin_template 的某个字段
    with open(os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json'),
              encoding='utf-8') as f:
        skin = json.load(f)
    print(f'\n【3】skin_template {len(skin)} 行')
    # 找哪个字段含这些数字
    tip_nums = {int(t) for t in ids}
    fields_with = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        for fk, fv in v.items():
            if isinstance(fv, int) and fv in tip_nums:
                fields_with.setdefault(fk, set()).add(fv)
            elif isinstance(fv, list):
                for x in fv:
                    if isinstance(x, int) and x in tip_nums:
                        fields_with.setdefault(fk, set()).add(x)
    print('  含 tips id 的字段:')
    for fk, vals in fields_with.items():
        print(f'    {fk}: {sorted(vals)}')

    # 反查链 C：painting 直接等于 tips id？
    print(f'\n【4】painting 反查')
    paints = {v.get('painting') for v in skin.values() if isinstance(v, dict) and v.get('painting')}
    print(f'  painting 总数 {len(paints)}')
    print(f'  painting 里含 "206023"/"302291": '
          f'{("206023" in paints, "302291" in paints)}')

    # ---------- 结论 ----------
    print('\n' + '=' * 88)
    print('【结论】')
    n_tips = len(ids)
    covered = len(hitA)
    print(f'  tips 配置 {n_tips} 条，能反查到 ship_l2d 行的 {covered} 条')

    with open(os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_runtime_meta.json'),
              encoding='utf-8') as f:
        meta = json.load(f)
    total_models = len(meta)
    print(f'  全库模型 {total_models} 个')

    if n_tips <= 3:
        print(f'\n  ⚠️ **tips 只有 {n_tips} 条配置**')
        print(f'  ⇒ 就算全部命中，覆盖率也就 {n_tips}/{total_models} = '
              f'{n_tips/total_models*100:.1f}%')
        print(f'  ⇒ **A 阶段收益极小，不值得实现**')
        print(f'  ⇒ 建议：仅记录为「游戏有这套机制但只配了 {n_tips} 个模型」，')
        print(f'     不为它增加前端分支（避免引入新风险）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
