#!/usr/bin/env python3
"""S557 按**完整键 (id, model, source_row_id)** 统计抽样结果。

## 为什么必须用完整键（本轮踩到）
```
`B-STATESET-033` 在 spec 里有**多个实例**：
  anninvwang_2 / 960012124  -> **PASS**（观测 3.0 == 期望 3.0）
  guanghui_7   / 20703701   -> CONFOUNDED（delta=0, range_abs=0）
⇒ 只按 id 统计会把两者混在一起，得出"这条是 CONFOUNDED"的错误结论
⇒ 审核上轮就指出过「同一 ID 对应多个不同模型」
```
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def summarize(path, label):
    j = json.load(open(path, encoding='utf-8'))
    rs = j.get('results') or []
    c = collections.Counter(r.get('verdict') for r in rs)
    np_ = c.get('PASS', 0)
    nf = c.get('FAIL', 0)
    ne = c.get('ERROR', 0)
    nc = c.get('CONFOUNDED', 0)
    den = np_ + nf + ne
    print('=' * 92)
    print(label)
    print('=' * 92)
    print('  总条数 %d   判定分布 %s' % (len(rs), dict(c)))
    rate = 100 * np_ / max(1, den)
    print('  通过率（分母 PASS+FAIL+ERROR） %d/%d = %.1f pct' % (np_, den, rate))
    cfrac = 100 * nc / max(1, len(rs))
    print('  CONFOUNDED 占全部 %d/%d = %.1f pct （独立指标，不进分母）'
          % (nc, len(rs), cfrac))
    print('')
    print('  完整键明细:')
    for r in rs:
        o = r.get('observed') or {}
        print('    %-9s %-17s %-15s row=%-12s base=%-6s after=%-6s want=%-6s %s'
              % (r.get('verdict'), r.get('id'), r.get('model'),
                 r.get('source_row_id'), o.get('baseline'), o.get('after'),
                 o.get('want'), str(r.get('why') or '')[:46]))
    print('')
    return c


def main():
    files = [('.diag/e_state30.json', 'state_set 抽样 30（逐触发组修复后）'),
             ('.diag/e_fix30.json', '全类型抽样 30（含旧口径）')]
    for f, lbl in files:
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p):
            print('缺 %s' % f)
            continue
        summarize(p, lbl)
    return 0


if __name__ == '__main__':
    sys.exit(main())