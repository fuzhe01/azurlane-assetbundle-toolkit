#!/usr/bin/env python3
"""ship_l2d.json 未接线字段的语义核查（C4 候选真源）。

背景：C4 = 「判定区被动作移出画面后，还能不能点」。
我们已经否证了两条候选：
  ① `getDrawableDynamicFlagIsVisible` ⇒ 44 区被压到 10（`Touch*` 静止态本就 vis=false，是设计）
  ② 顶点退化 0.5×0.5 ⇒ 静止标记件与被移出件相同，区分不了
  ③ `CubismHitDrawable { Name }` ⇒ 全库 264 个包 **0 实例**（运行时 AddComponent）

⇒ 本轮换方向：从 `ship_l2d.json` 里**从未被读过的字段**找。
  已知真源 34 字段中，`SOURCE_OF_TRUTH.md` 标「未接线」/「未使用」的有：
     `save_parameter`(2505)  `revert_action_index`(2505)  `shop_action`(2505)
     `mode`(2505)  `start_value`(2505)  `offset_circle`(1)  `action_trigger_active.idle_focus`(164)

本脚本只做描述性普查，不做推断：每个字段打印值分布 + 与关键字段的共现关系。

用法:
  py -3 scripts/diag/c4_unwired_fields.py
  py -3 scripts/diag/c4_unwired_fields.py --field save_parameter
"""
import os
import sys
import json
import argparse
import collections

sys.stdout.reconfigure(encoding='utf-8')


def load():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..',
                     'inputs', 'azdata', 'ship_l2d.json')
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    return [v for v in d.values() if isinstance(v, dict)]


def ne(r, f):
    return r.get(f) not in (None, '', [], {})


def dist(rows, f, top=12):
    c = collections.Counter()
    for r in rows:
        v = r.get(f)
        if isinstance(v, list):
            c['[%d..%d]' % (v[0], v[-1]) if v and isinstance(v[0], (int, float)) else str(v)[:30]] += 1
        elif isinstance(v, dict):
            c['dict{ ' + ','.join(list(v)[:4]) + ' }'] += 1
        else:
            c[repr(v)[:40]] += 1
    return c.most_common(top)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--field', default=None)
    a = ap.parse_args()
    rows = load()
    print(f'ship_l2d 行数 = {len(rows)}\n')

    fields = ['mode', 'save_parameter', 'revert_action_index', 'shop_action',
              'start_value', 'offset_circle', 'limit_time', 'drag_direct']

    for f in fields:
        if a.field and f != a.field:
            continue
        print(f'=== {f} ===  非空 {sum(1 for r in rows if ne(r, f))}/{len(rows)}')
        for v, c in dist(rows, f):
            print(f'   {v:28s} ×{c}')
        # 与「有无 action」交叉
        has_at = [r for r in rows if isinstance(r.get('action_trigger'), dict)]
        if has_at:
            c2 = collections.Counter(repr(r.get(f))[:30] for r in has_at)
            print(f'   └ 在「有 action_trigger」的 {len(has_at)} 行里: {c2.most_common(6)}')
        print()

    print('=== action_trigger_active.idle_focus（164 行）===')
    n = 0
    for r in rows:
        ata = r.get('action_trigger_active')
        if isinstance(ata, dict) and ata.get('idle_focus') not in (None, '', [], {}):
            if n < 12:
                print(f'   id={r["id"]} draw={r.get("draw_able_name")} ata={json.dumps(ata, ensure_ascii=False)[:160]}')
            n += 1
    print(f'   共 {n} 行带 idle_focus')
    return 0


if __name__ == '__main__':
    sys.exit(main())
