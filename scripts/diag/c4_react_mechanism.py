#!/usr/bin/env python3
"""C4 真源判定：游戏里「判定区随动作移出画面后不再可点」的机制到底叫什么。

## 这轮已经排除的（不要再试）

| 候选 | 否证依据 |
|---|---|
| `getDrawableDynamicFlagIsVisible` | 44 区被压到 10；`Touch*` 静止态本就 `vis=false`（是设计，不是失效信号） |
| 顶点退化 0.5×0.5 | 静止标记件与被移出件**相同**，区分不了 |
| `CubismHitDrawable` 组件实例 | 264 个源包 **0 实例**（运行时 AddComponent） |
| `CubismRaycastable.Precision` | 全库 91 个都是 0（BoundingBox），没有别的字段 |

## 本轮从 `global-metadata.dat` 读出的真源（有 md 证据，不是猜）

`Live2dChar`（`Assets\\Scripts\\Core\\ObBase\\Live2dChar.cs`）的方法表：

```
Awake / Start / SetReactMotions / OnFinishAnim / OnAnimEvent / SetAction
OnTransformParentChanged / AutoSetCamera / SetCenterPart
★SetTouchParts / ★SetDragParts / ★GetTouchPart / ★GetDragPart
SetParaRange / Update / SetMouseInputActions / GetCubismParameter
GetDrawablePart / SetParameterValue / LateUpdate
★FixedReactRange / ★IgonreReactPos / AddParameterValue / removeParameterValue
ChangeParameterData
```

字段表（32 个，其中 **序列化只有 9 个**，其余是运行时）：
```
序列化: physicsFile  DragRateX  DragRateY  ResponseClick  reactPos  DampingTime
        screenPos    inDrag      (m_Name)
运行时: raycaster  touchParts  DragParts  hitResults  react  reactMotions
        DragCheckRate  paraRanges  phyCtrl  _CustomParameterDic  FinishAction
        EventAction  ignoreReact  mouseInputDown  mouseInputUp  startPos
        tgtCamera  animator  _model  _modelAllParameters  VelocityVector
        _sources  _destinations
```

⇒ **`SetTouchParts` / `SetDragParts` / `FixedReactRange` 说明游戏会在运行时
按状态**重算**判定区集合**，而不是「注册一次就永远可点」。
本脚本要验证这条机制在**游戏配置表**里有没有对应字段，以及我们缺了什么。

## 判据

对 `ship_l2d.json` 的每个「判定区」条目，检查：
  a. `parts_data` 是否给出「该区驱动哪些部件/档位」（`SetTouchParts` 的数据来源）
  b. `react_condition` 的 `idle_on/idle_off` 是否就是「哪些待机态下可响应」（`FixedReactRange` 的等价物）
  c. `action_trigger_active.enable/ignore` 是否给出「播放期间禁触发」（状态门控）
  d. 三者组合后能否解释「移出画面 ⇒ 不可点」

用法:
  py -3 scripts/diag/c4_react_mechanism.py
  py -3 scripts/diag/c4_react_mechanism.py --ship-id 10517405
"""
import os
import sys
import json
import argparse
import collections

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def load():
    p = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
    with open(p, encoding='utf-8') as f:
        return [v for v in json.load(f).values() if isinstance(v, dict)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship-id', type=int, default=None)
    a = ap.parse_args()
    rows = load()

    print(f'ship_l2d 行数 = {len(rows)}\n')

    # ---------- ① react_condition：状态级门控（FixedReactRange 的等价物）----------
    print('=' * 74)
    print('① `react_condition` —— 与 Live2dChar.FixedReactRange / IgonreReactPos 对照')
    rc_rows = [r for r in rows if r.get('react_condition') not in (None, '', [], {})]
    print(f'   非空 {len(rc_rows)} 行')
    shapes = collections.Counter()
    for r in rc_rows:
        v = r['react_condition']
        shapes[tuple(sorted(v.keys())) if isinstance(v, dict) else type(v).__name__] += 1
    for s, c in shapes.most_common():
        print(f'   key 组合 {s} ×{c}')
    print('   样例:')
    for r in rc_rows[:8]:
        print(f'     id={r["id"]} draw={r.get("draw_able_name")} '
              f'rc={json.dumps(r["react_condition"], ensure_ascii=False)[:180]}')

    # ---------- ② parts_data：SetTouchParts 的数据来源？----------
    print('\n' + '=' * 74)
    print('② `parts_data` —— 与 Live2dChar.SetTouchParts 对照')
    pd_rows = [r for r in rows if r.get('parts_data') not in (None, '', [], {})]
    print(f'   非空 {len(pd_rows)} 行')
    for r in pd_rows[:8]:
        print(f'     id={r["id"]} draw={r.get("draw_able_name")} '
              f'parts_data={json.dumps(r["parts_data"], ensure_ascii=False)[:200]}')

    # ---------- ③ 三者的组合覆盖 ----------
    print('\n' + '=' * 74)
    print('③ 谁有「状态级门控」信息（react_condition ∪ action_trigger_active.enable/ignore）')
    have_any = 0
    have_rc_only = have_ata_only = have_both = have_neither = 0
    for r in rows:
        rc = r.get('react_condition') not in (None, '', [], {})
        ata = r.get('action_trigger_active')
        has_ig = isinstance(ata, dict) and (
            ata.get('ignore') not in (None, '', [], {}) or
            ata.get('enable') not in (None, '', [], {}))
        if rc and has_ig:
            have_both += 1
        elif rc:
            have_rc_only += 1
        elif has_ig:
            have_ata_only += 1
        else:
            have_neither += 1
        if rc or has_ig:
            have_any += 1
    print(f'   两者都有 {have_both}   仅 react_condition {have_rc_only}   '
          f'仅 ata.enable/ignore {have_ata_only}   都没有 {have_neither}')
    print(f'   ⇒ 有状态门控信息的 {have_any}/{len(rows)} = {have_any/len(rows)*100:.1f}%')

    # ---------- ④ 关键判据：移出画面 = 该区所属待机组变了吗？----------
    print('\n' + '=' * 74)
    print('④ 判据检查：`react_condition` 的 idle_on/idle_off 是否覆盖「当前待机」')
    c = collections.Counter()
    for r in rows:
        rc = r.get('react_condition')
        if not isinstance(rc, dict):
            continue
        for k in rc:
            c[k] += 1
    print(f'   react_condition 的 key 分布: {c.most_common()}')

    if a.ship_id:
        print('\n' + '=' * 74)
        for r in rows:
            if r.get('id') == a.ship_id:
                print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
