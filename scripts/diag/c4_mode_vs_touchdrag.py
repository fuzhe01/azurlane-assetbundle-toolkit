#!/usr/bin/env python3
"""验证：`ship_l2d.json` 的 `mode` 字段是否就是 `Live2dChar.SetTouchParts / SetDragParts` 的分类依据。

## 线索链（全部来自 md 反查，不是猜）

`Live2dChar`（`Assets\\Scripts\\Core\\ObBase\\Live2dChar.cs`）的方法表（md 读出）：
```
SetCenterPart | ★SetTouchParts | ★SetDragParts | ★GetTouchPart | ★GetDragPart
SetParaRange | Update | SetMouseInputActions | GetCubismParameter
GetDrawablePart | SetParameterValue | LateUpdate | ★FixedReactRange | IgonreReactPos
```
字段表（32 个，**序列化只有 9 个**，其余运行时）：
```
运行时: raycaster touchParts DragParts hitResults react reactMotions
        DragCheckRate paraRanges phyCtrl ignoreReact ...
```

⇒ `touchParts` / `DragParts` 是**两个独立的区集合**，各由 `SetTouchParts` / `SetDragParts` 填充。
⇒ 如果 `ship_l2d.json` 的 `mode` 是这两者的选择子，那它就是 C4 的缺失真源。

## 判据（三条，必须同时成立才算 `mode` = 区类型）

1. **前缀一致性**：`mode=1` 的 `draw_able_name` 应以 `Touch` 为主，`mode=2` 应以 `Drag` 为主
   （若 `mode` 与区名无关，则第一个判据就不成立）
2. **互斥性**：同一模型的同一 `draw_able_name` 不应同时出现在两个 mode 下
3. **完备性**：所有 `TouchIdle*` / `TouchDrag*` 应能被 mode 覆盖（无 mode 者=0）

用法:
  py -3 scripts/diag/c4_mode_vs_touchdrag.py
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
        rows = [v for v in json.load(f).values() if isinstance(v, dict)]
    # skin_id 由 build_ship_l2d_map 映射到模型名；这里直接用 ship_skin_id 分组
    return rows


def draw_kind(name):
    n = (name or '').strip()
    if not n:
        return 'none'
    if n.lower().startswith('touchidle'):
        return 'TouchIdle'
    if n.lower().startswith('touchdrag'):
        return 'TouchDrag'
    if n.lower().startswith('touchhead'):
        return 'TouchHead'
    if n.lower().startswith('touchbody'):
        return 'TouchBody'
    if n.lower().startswith('touchspecial'):
        return 'TouchSpecial'
    if n.lower().startswith('touch'):
        return 'TouchOther'
    return 'other'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', type=int, default=8)
    a = ap.parse_args()
    rows = load()
    print(f'ship_l2d 行数 = {len(rows)}\n')

    # ---------- 判据 1：mode × 区名前缀 ----------
    print('=' * 74)
    print('【判据 1】mode × draw_able_name 前缀分布')
    tab = collections.defaultdict(collections.Counter)
    for r in rows:
        m = r.get('mode')
        tab[m][draw_kind(r.get('draw_able_name'))] += 1
    kinds = ['TouchIdle', 'TouchDrag', 'TouchHead', 'TouchBody', 'TouchSpecial',
             'TouchOther', 'other', 'none']
    print(f'  {"mode":>6} ' + ' '.join(f'{k:>13}' for k in kinds) + f' {"合计":>7}')
    for m in sorted(tab):
        row = tab[m]
        tot = sum(row.values())
        print(f'  {m:>6} ' + ' '.join(f'{row.get(k,0):>13}' for k in kinds) + f' {tot:>7}')

    # 比例（去掉 none/other，只看 Touch* 内部）
    print('\n  只看 Touch* 内部比例:')
    for m in sorted(tab):
        row = tab[m]
        ti = row.get('TouchIdle', 0)
        td = row.get('TouchDrag', 0)
        s = ti + td
        if s:
            print(f'    mode={m}: TouchIdle={ti} TouchDrag={td} '
                  f'⇒ Idle 占 {ti/s*100:.1f}% / Drag 占 {td/s*100:.1f}%')
        else:
            print(f'    mode={m}: 无 TouchIdle/TouchDrag')

    # ---------- 判据 2：互斥性 ----------
    print('\n' + '=' * 74)
    print('【判据 2】同模型同 draw_able_name 是否跨 mode 重复出现')
    key2modes = collections.defaultdict(set)
    for r in rows:
        k = (r.get('ship_skin_id'), (r.get('draw_able_name') or '').lower())
        if k[1]:
            key2modes[k].add(r.get('mode'))
    both = [(k, v) for k, v in key2modes.items() if len(v) > 1]
    print(f'  同 (skin_id, draw) 出现在多个 mode 的: {len(both)} 组')
    for k, v in both[:a.show]:
        print(f'    {k} → modes={v}')
    if not both:
        print('  ⇒ ✅ 完全互斥，mode 是「每个区一个类型」')

    # ---------- 判据 3：完备性 ----------
    print('\n' + '=' * 74)
    print('【判据 3】每个区是否都有 mode（无 mode 即无法分类）')
    c = collections.Counter()
    for r in rows:
        if draw_kind(r.get('draw_able_name')) in ('none', 'other'):
            continue
        c[r.get('mode')] += 1
    print(f'  有 Touch* 名的行按 mode: {dict(c)}  （None 计数 = 无法分类）')

    # ---------- 附：mode 与其他字段的联动 ----------
    print('\n' + '=' * 74)
    print('【附】mode 与其它字段的联动（判断 mode 语义是否只关乎区类型）')
    for f in ('drag_direct', 'ignore_action', 'ignore_react', 'limit_time',
              'save_parameter', 'revert_action_index', 'shop_action'):
        print(f'  {f}:')
        for m in sorted(tab):
            sub = [r for r in rows if r.get('mode') == m]
            cc = collections.Counter(repr(r.get(f))[:16] for r in sub)
            print(f'     mode={m}: {cc.most_common(5)}')

    print('\n' + '=' * 74)
    print('【附2】mode=2 的 195 行样例')
    n = 0
    for r in rows:
        if r.get('mode') == 2 and n < a.show:
            print(f'   id={r["id"]} draw={r.get("draw_able_name")!r} '
                  f'param={r.get("parameter")!r} at={json.dumps(r.get("action_trigger"), ensure_ascii=False)[:90]}')
            n += 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
