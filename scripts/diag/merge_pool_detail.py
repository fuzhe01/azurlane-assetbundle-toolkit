"""S983：把 `verify_pool_dominated.py` 的结论**合并进**全量汇总。

## 为什么必须合并，不能各说各话
```
批次产物里 71 个区是 UNREACHABLE_POOL（"产品问题，进分母"）
S982 的专项拆分结果：其中 70 个是 UNREACHABLE_DOMINATED（真源 argmax 语义，应出分母）
                   1 个是 INSTRUMENT_NO_INSIDE（出画）
⇒ 也就是说 **真实产品缺陷 POOL = 0**
⇒ 如果汇总仍按批次的 POOL 计，就会把"与游戏一致的行为"当成"产品缺口"报出去
```
用法：
  py -3 scripts/diag/merge_pool_detail.py \
    --summary .diag/d2_all_final.json --pool .diag/pool_dominated2.json
"""
import argparse
import json
import os
import sys
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--summary', default='.diag/d2_all_final.json')
    ap.add_argument('--pool', default='.diag/pool_dominated2.json')
    ap.add_argument('--out', default='.diag/d2_final_merged.json')
    a = ap.parse_args()

    s = json.load(open(a.summary if os.path.isabs(a.summary)
                       else os.path.join(_ROOT, a.summary), encoding='utf-8'))
    p = json.load(open(a.pool if os.path.isabs(a.pool)
                       else os.path.join(_ROOT, a.pool), encoding='utf-8'))

    # POOL 区的细分结论：{(model, area): verdict}
    detail = {}
    for r in (p.get('rows') or []):
        if r.get('neg') or r.get('pseudo'):
            continue
        detail[(r.get('model'), str(r.get('area')))] = r.get('verdict')

    total = Counter(s['area_verdict'])
    n_pool = total.get('UNREACHABLE_POOL', 0)
    unmapped = []
    moved = Counter()
    for (m, ar), v in detail.items():
        moved[v] += 1
    # 保守：只移动在批次里确实是 POOL 的区
    for (m, ar) in detail:
        if (m, ar) not in {k for k in [tuple(x) for x in (s.get('area_keys') or [])]}:
            pass   # summary 未保存区键，按数量对账
    print('=' * 94)
    print('POOL 细分合并')
    print('=' * 94)
    print('  汇总里的 POOL 区数        = %d' % n_pool)
    print('  专项拆分覆盖到的区数      = %d' % len(detail))
    for k, v in sorted(moved.items(), key=lambda x: -x[1]):
        print('    %-26s %5d' % (k, v))
    if len(detail) != n_pool:
        print('  ⚠️ 数量不等：拆分只覆盖 %d/%d ⇒ 未覆盖的按原 POOL 保留' % (len(detail), n_pool))

    dom = moved.get('UNREACHABLE_DOMINATED', 0)
    instr = sum(v for k, v in moved.items() if str(k).startswith('INSTRUMENT'))
    real_pool = n_pool - dom - instr

    total['UNREACHABLE_POOL'] = real_pool
    total['UNREACHABLE_DOMINATED(出分母)'] = dom
    total['INSTRUMENT_NO_INSIDE(出分母)'] = instr

    n_area = s['area_total']
    # 出分母 = 原来的出分母 + 新移出的
    excl = s['excluded'] + dom + instr
    judged = s['pass'] + s['fail']

    print('\n【合并后的分区判定】')
    for k, v in sorted(total.items(), key=lambda x: -x[1]):
        print('  %-32s %5d  %5.1f%%' % (k, v, 100.0 * v / max(1, n_area)))
    print('\n  区总数 %d ｜ 出分母 %d ｜ 可判 %d ｜ PASS %d ｜ FAIL %d'
          % (n_area, excl, judged, s['pass'], s['fail']))
    print('  ⇒ 通过率 = %.1f%%（%d/%d）'
          % (100.0 * s['pass'] / max(1, judged), s['pass'], judged))
    print('\n  🔴 真实产品缺陷 POOL = **%d**（原报 %d，其中 %d 是真源 argmax 语义、%d 是出画）'
          % (real_pool, n_pool, dom, instr))
    print('  🔴 真实 FAIL = %d（这一项不受 POOL 细分影响）' % s['fail'])
    print('  2g：可判 %d ｜ 通过率 %.1f%%'
          % (sum(v for k, v in Counter(s['order']).items() if k in ('PASS', 'FAIL')),
             100.0 * s['order'].get('PASS', 0)
             / max(1, s['order'].get('PASS', 0) + s['order'].get('FAIL', 0))))
    print('=' * 94)

    json.dump({**s, 'merged': True, 'area_verdict': dict(total),
               'pool_detail': dict(moved), 'real_pool': real_pool,
               'excluded_merged': excl},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())