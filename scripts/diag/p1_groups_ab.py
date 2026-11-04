#!/usr/bin/env python3
"""小样本对照：Groups 真源 vs 现有产物（改 fix_model3 之前的影响面盘点）。

按 R1 规则，改动前必须先量：**哪些模型会变、变成什么**。

## 三类结果
- `SAME`: 真源与产物一致 ⇒ 不受影响
- `DIFF`: 真源存在但与产物不同 ⇒ **本次修复会改它**
- `NO_TRUTH`: 源包无标记组件 ⇒ fix_model3 回退 moc3 探测，产物不变
- `NO_OUT`: 无产物

用法:
  py -3 scripts/diag/p1_groups_ab.py
  py -3 scripts/diag/p1_groups_ab.py --show 20
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

TRUTH = os.path.join(P.ROOT, '.diag', 'group_truth.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', type=int, default=15)
    ap.add_argument('--write', default=None, help='把差异表写成 JSON')
    a = ap.parse_args()

    if not os.path.exists(TRUTH):
        print(f'✗ 缺真源 {TRUTH}，先跑 scripts/extract_group_truth.py')
        return 2
    with open(TRUTH, encoding='utf-8') as f:
        truth = json.load(f)

    l2d = os.path.join(P.OUT, 'Live2D')
    models = sorted(d for d in os.listdir(l2d)
                    if os.path.isdir(os.path.join(l2d, d)))

    stats = collections.Counter()
    diffs = []
    for mk in models:
        m3 = os.path.join(l2d, mk, mk + '.model3.json')
        if not os.path.isfile(m3):
            stats['NO_OUT'] += 1
            continue
        try:
            with open(m3, encoding='utf-8') as f:
                d3 = json.load(f)
            groups = {g.get('Name'): sorted(g.get('Ids') or [])
                      for g in (d3.get('Groups') or [])}
        except Exception:
            stats['READ_FAIL'] += 1
            continue
        t = truth.get(mk)
        if not t:
            stats['NO_TRUTH'] += 1
            continue
        changed = []
        for name, ids in t.items():
            want = sorted(ids)
            got = groups.get(name)
            if got != want:
                changed.append({'group': name, 'want': want, 'got': got})
        if changed:
            stats['DIFF'] += 1
            diffs.append({'model': mk, 'changes': changed})
        else:
            stats['SAME'] += 1

    print('=' * 92)
    print(f'Groups 真源 vs 产物 影响面（{len(models)} 模型）')
    print('=' * 92)
    for k in ('SAME', 'DIFF', 'NO_TRUTH', 'NO_OUT', 'READ_FAIL'):
        print(f'  {k:<12}{stats.get(k,0)}')

    print(f'\n=== 会被本次修复改动的模型（{len(diffs)} 个）===')
    for d in diffs[:a.show]:
        print(f'  ▌{d["model"]}')
        for c in d['changes']:
            print(f'     {c["group"]}: 产物 {c["got"]} → 真源 {c["want"]}')
    if len(diffs) > a.show:
        print(f'  … 余 {len(diffs)-a.show} 个')

    # 按 group 分类统计
    byg = collections.Counter()
    for d in diffs:
        for c in d['changes']:
            byg[c['group']] += 1
    print(f'\n按分组: {dict(byg)}')

    if a.write:
        with open(a.write, 'w', encoding='utf-8') as f:
            json.dump({'stats': dict(stats), 'diffs': diffs}, f,
                      ensure_ascii=False, indent=1)
        print(f'\n已写入 {a.write}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
