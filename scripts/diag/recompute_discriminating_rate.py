#!/usr/bin/env python3
"""S853 只按「可判条目」重算通过率（审核建议 2 的落地）。

## 为什么必须重算
```
S844/S848 报 83.3%（35 PASS / 42 可判）
但按曲线性质分流后：
  7 条 FAIL  → 7/7 落在 NO_DISCRIMINATION  ⇒ **全是假 FAIL**
 35 条 PASS → 6 条落在 NO_DISCRIMINATION  ⇒ 6 条假 PASS
⇒ 83.3% 两端都被曲线污染，不能对外用
```

## 重算口径（三层，必须分开报，不许合并）
```
A 全样本   80 条：PASS/FAIL/CONF/ERR 原样（供对照，不作为结论）
B 剔除无区分力：只保留 JUDGEABLE 的条目，重算 PASS/FAIL
C 严格口径 ：B 里再剔除 CONFOUNDED 与 ERROR，只算 PASS/(PASS+FAIL)
```

## 判据
```
· 三层数字必须同时输出，任何一层单独引用都算「分母造假」（PLAN 修正 2）
· 输出必须含「分母来源」一句话，可被复核
```

用法：py -3 scripts/diag/recompute_discriminating_rate.py [eval.json]
"""
import json
import os
import sys
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

EVAL = os.path.join(_ROOT, '.diag', 's848_ku80.json')
PRE = os.path.join(_ROOT, '.diag', 'prescreen_curve.json')


def main():
    ev_path = sys.argv[1] if len(sys.argv) > 1 else EVAL
    ev = json.load(open(ev_path, encoding='utf-8'))
    pre = json.load(open(PRE, encoding='utf-8'))
    P = {r['uid']: r for r in pre['rows']}

    print('评估结果: %s' % os.path.basename(ev_path))
    print('分流表  : %s（%d 条 state_set）' % (os.path.basename(PRE), len(P)))
    print()

    rows = ev['results']
    for r in rows:
        uid = '%s@%s' % (r.get('id'), r.get('model'))
        r['_uid'] = uid
        r['_pre'] = (P.get(uid) or {}).get('verdict', 'NOT_IN_PRESCREEN')

    # ── A 全样本 ──
    ca = Counter(r.get('verdict') for r in rows)
    print('=' * 84)
    print('A 全样本（%d 条）—— 仅供对照，**不作为结论**' % len(rows))
    print('=' * 84)
    for k in ['PASS', 'FAIL', 'CONFOUNDED', 'ERROR', 'SKIP']:
        if ca.get(k):
            print('  %-12s %3d' % (k, ca[k]))
    judged_a = ca.get('PASS', 0) + ca.get('FAIL', 0)
    print('  最窄口径 PASS/(PASS+FAIL) = %d/%d = %.1f%%'
          % (ca.get('PASS', 0), judged_a, 100.0 * ca.get('PASS', 0) / max(judged_a, 1)))

    # ── B 只算可判 ──
    jud = [r for r in rows if r['_pre'] == 'JUDGEABLE']
    cb = Counter(r.get('verdict') for r in jud)
    print()
    print('=' * 84)
    print('B 只保留「可判」条目（%d 条，剔除 %d 条无区分力）'
          % (len(jud), len(rows) - len(jud)))
    print('  口径：该参数在触发组曲线里且 nature==anim ⇒ 观测值可能是曲线自己产出的 ⇒ 剔除')
    print('=' * 84)
    for k in ['PASS', 'FAIL', 'CONFOUNDED', 'ERROR', 'SKIP']:
        if cb.get(k):
            print('  %-12s %3d' % (k, cb[k]))
    judged_b = cb.get('PASS', 0) + cb.get('FAIL', 0)
    print('  最窄口径 PASS/(PASS+FAIL) = %d/%d = %.1f%%'
          % (cb.get('PASS', 0), judged_b, 100.0 * cb.get('PASS', 0) / max(judged_b, 1)))

    # ── C 严格：再剔 CONF/ERR ──
    print()
    print('=' * 84)
    print('C 严格口径详情')
    print('=' * 84)
    print('  PASS 明细（可判 + 判 PASS）：')
    for r in jud:
        if r.get('verdict') == 'PASS':
            reason = (P.get(r['_uid']) or {}).get('why', '')
            print('    ✅ %-34s %s' % (r['_uid'][:34], reason[:44]))
    print('  FAIL 明细（可判 + 判 FAIL）：')
    any_fail = False
    for r in jud:
        if r.get('verdict') == 'FAIL':
            any_fail = True
            print('    ❌ %-34s %s' % (r['_uid'][:34], str(r.get('why'))[:56]))
    if not any_fail:
        print('    （空 —— 可判条目里 0 条 FAIL）')

    # ── 被剔除的 7 条 FAIL 去哪了 ──
    print()
    print('=' * 84)
    print('被剔除条目的原判决分布（证明剔除的是哪一类）')
    print('=' * 84)
    nd = [r for r in rows if r['_pre'] == 'NO_DISCRIMINATION']
    cn = Counter(r.get('verdict') for r in nd)
    for k, v in sorted(cn.items(), key=lambda x: -x[1]):
        print('  %-12s %3d' % (k, v))
    print('  ⇒ 这 %d 条里的 PASS/FAIL 都不可信（曲线自己就能产出观测值）' % len(nd))

    out = os.path.join(_ROOT, '.diag', 'recomputed_rate.json')
    json.dump({'source': ev_path,
               'A_all': dict(ca),
               'B_judgeable': dict(cb),
               'n_judgeable': len(jud),
               'n_nodisc': len(nd),
               'nodisc_verdicts': dict(cn),
               'narrow_A': [ca.get('PASS', 0), judged_a],
               'narrow_B': [cb.get('PASS', 0), judged_b]},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
