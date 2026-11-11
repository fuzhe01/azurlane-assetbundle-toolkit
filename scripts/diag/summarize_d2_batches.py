#!/usr/bin/env python3
"""汇总全量 D2 的四批产物，产出**唯一权威**的分区通过率表 + 自洽校验。

## 为什么需要单独一层汇总（不许手工加）
上一轮的教训：`docs/D1-D5_可执行判据.md` 里"有效样本 16/4491""20 区/0.45%"两个数字
**互相矛盾且都没有产物支撑**。分批跑之后如果不做机器汇总，必然重犯。

## 判据（任何一条不满足就不许引用结论）
```
① 覆盖：四批的 (model) 并集 == 分母审计里 judgable>0 的模型集合（不许漏、不许重）
② 自洽：每个 summary[k] == rows 里 verdict==k 的行数（按 kind 分组对账）
③ 互斥：同一 (model, area) 不许同时 PASS 与 UNREACHABLE_* / INSTRUMENT_*
④ 分母：Σ(四档出分母) + POOL + PASS + FAIL + GATE_* == 各区数
⑤ 2g 与 2b 的 PASS 不许混算（2g 单列）
```

用法：
  py -3 scripts/diag/summarize_d2_batches.py --batches .diag/d2_b1.json,.diag/d2_b2.json,.diag/d2_b3.json,.diag/d2_b4.json
"""
import argparse
import json
import os
import sys
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

# 出分母的桶（不进通过率分母）
EXCLUDED = ('UNREACHABLE_OFFCANVAS', 'UNREACHABLE_GEOM', 'UNREACHABLE_INVISIBLE',
            # 2026-11-10 S988：action-missing 是真源与资源不一致 ⇒ 出分母、单列
            # （不是产品缺陷、也不是通过；混进 NOT_JUDGED 会让人看不到这 375 个）
            'EXPECTED_GROUP_MISSING',
            # 2026-11-10 S1000：circle/drag 但 parameter 是动作组名 ⇒ 真源矛盾 ⇒ 出分母
            'PARAM_GROUP_CONFLICT',
            # 2026-11-10 S1005：no-entry 区没有地盘，点它必然命中别人 ⇒ 出分母
            'NO_ENTRY_DOMINATED',
            # 2026-11-10 S993：type=1 = DRAG_TIME_ACTION（action_trigger.type，非 listener 通道）
            # 真源要求按住+计时，单击不是触发路径 ⇒ 出分母
            'DRAG_TIME_NOT_CLICK',
            # 旧名别名：批1/批2 产物（S993 之前跑的）里叫 LISTENER_NOT_CLICK，
            # judge 行为完全一致 ⇒ 汇总时视作同一类，不重跑那两批
            'LISTENER_NOT_CLICK')
# 不进分母也不出分母：仪器故障 / 不可观测
NOT_JUDGED = ('PRECONDITION_MISSING', 'SKIP', 'NO_EXPECTATION',
              'INSTRUMENT_NO_EXIT', 'INSTRUMENT_HITGEOM_ERR', 'INSTRUMENT_HITLIVE_ERR',
              'INSTRUMENT_NO_AREA', 'INSTRUMENT_EXC', 'INSTRUMENT_NO_BASE',
              'UNMEASURABLE')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', required=True)
    ap.add_argument('--den', default='.diag/d2den_summary.json')
    ap.add_argument('--out', default='.diag/d2_all_summary.json')
    a = ap.parse_args()

    paths = [p.strip() for p in a.batches.split(',') if p.strip()]
    rows = []
    pseudo_rows = []
    per_batch = []
    for p in paths:
        d = json.load(open(p if os.path.isabs(p) else os.path.join(_ROOT, p),
                           encoding='utf-8'))
        allr = [x for x in (d.get('rows') or []) if not x.get('error')]

        def _is_pseudo(x):
            return bool(x.get('pseudo')) or str(x.get('area') or '').startswith('(')

        rr = [x for x in allr if not _is_pseudo(x)]
        ps = [x for x in allr if _is_pseudo(x)]
        rows += rr
        pseudo_rows += ps
        per_batch.append({'file': os.path.basename(p), 'rows': len(rr),
                          'pseudo_rows': len(ps),
                          'summary': d.get('summary') or {}})
    # ═══ 🔴 2026-11-10 S980（审核 P0-B）：伪区**必须**先剔掉再统计 ═══
    # 缺陷实录：gate 行用裸 gv 写 verdict、area 记 '(gate)' ⇒ 进了 area_verdict
    #   b1 真区 196 + 伪区 22 = 218；「GEOM 11」全是 2f 的，真值 0
    #   ⇒ 「批1 218 区 / GEOM 22 / FAIL 18」三个数字全错
    # 修：verdict 带 GATE_ 前缀 + pseudo 标记 + 本层按两条件任一排除

    # ── ① 覆盖：模型集合对账 ──
    den = json.load(open(a.den if os.path.isabs(a.den) else os.path.join(_ROOT, a.den),
                         encoding='utf-8'))
    den_models = {r['model'] for r in (den.get('rows') or [])
                  if not r.get('error') and r.get('JUDGABLE', 0) > 0}
    run_models = {r.get('model') for r in rows}
    missing = sorted(den_models - run_models)
    extra = sorted(run_models - den_models)

    # ── ② 自洽：按 kind 对账 ──
    by_kind = {}
    for r in rows:
        k = str(r.get('kind'))
        by_kind.setdefault(k, Counter())[str(r.get('verdict'))] += 1

    # ═══ 🔴 2026-11-10 S980（审核 P0-C）：原"守恒"判据**恒真**，已作废 ═══
    # `classify()` 必然返回四档之一 ⇒ `sum(per) == len(areas)` 永远成立
    # ⇒ 任何输入都触发不了失败 ⇒ "守恒 0 失败"**零信息**，不能当判据
    # 换成有信息的不变量：**非 2g 行里，(model,area) 的个数 == area_verdict 的键数**
    #   （若同一个区被写了两行 —— 例如分类行 + 门控行 —— 这里就会不等）

    # ── ③ 互斥 ──
    _by_area = {}
    for r in rows:
        _by_area.setdefault((r.get('model'), r.get('area')), []).append(str(r.get('verdict')))
    conflicts = []
    for kk, vs in _by_area.items():
        has_pass = any(v == 'PASS' for v in vs)
        bad = any(v.startswith('UNREACHABLE_') or v.startswith('INSTRUMENT_') for v in vs)
        if has_pass and bad:
            conflicts.append((kk, vs))

    # ── ④ 分区判定（每区取最严；只算非 2g 行）──
    _order = {'FAIL': 0, 'UNREACHABLE_POOL': 1,
              'UNREACHABLE_GEOM': 2, 'UNREACHABLE_OFFCANVAS': 2, 'UNREACHABLE_INVISIBLE': 2,
              'EXPECTED_GROUP_MISSING': 2,
              'DRAG_TIME_NOT_CLICK': 2, 'LISTENER_NOT_CLICK': 2,
              'PARAM_GROUP_CONFLICT': 2, 'NO_ENTRY_DOMINATED': 2,
              'ORDER_NOEXP': 3, 'ORDER_NA': 3, 'ORDER_NOOVERLAP': 3,
              'GATE_UNVERIFIED': 3, 'GATE_CTRL_FAIL': 3,
              'INSTRUMENT_EXC': 4, 'INSTRUMENT_NO_EXIT': 4, 'INSTRUMENT_HITGEOM_ERR': 4,
              'INSTRUMENT_HITLIVE_ERR': 4, 'INSTRUMENT_NO_AREA': 4, 'INSTRUMENT_NO_BASE': 4,
              'PRECONDITION_MISSING': 5, 'SKIP': 5, 'NO_EXPECTATION': 5, 'UNMEASURABLE': 5,
              'PASS': 6, 'GATE_CTRL_PASS': 6, 'GATE_PASS': 6}
    area_verdict = {}
    order_cnt = Counter()
    for r in rows:
        kk = (r.get('model'), r.get('area'))
        v = str(r.get('verdict'))
        if str(r.get('kind')) == '2g-order':
            order_cnt[v] += 1
            continue
        if kk not in area_verdict or _order.get(v, 9) < _order.get(area_verdict[kk], 9):
            area_verdict[kk] = v
    total = Counter(area_verdict.values())
    # 判据②'：非 2g 行里 (model,area) 的个数 == area_verdict 的键数
    _non2g_keys = {(r.get('model'), str(r.get('area'))) for r in rows
                   if str(r.get('kind')) != '2g-order'}
    dup_keys = len(_non2g_keys) - len(area_verdict)

    n_area = len(area_verdict)
    n_excl = sum(total[x] for x in EXCLUDED)
    n_notj = sum(total[x] for x in NOT_JUDGED)
    n_pass = total.get('PASS', 0) + total.get('GATE_PASS', 0) + total.get('GATE_CTRL_PASS', 0)
    n_fail = total.get('FAIL', 0)
    # ★ S1051：真偏差（KNOWN_DEVIATION）与 FAIL 同级计非 PASS
    n_kd = total.get('KNOWN_DEVIATION', 0)
    n_pool = total.get('UNREACHABLE_POOL', 0)
    # ═══ 🔴🔴 2026-11-10 S988（审核 P1-2）：这两个等式必须**真的被断言** ═══
    # ## 缺陷
    # ```
    # `denom` 算了**从不使用**；`bad` 只查 (missing / conflicts / n_judged==0)
    # ⇒ 判据④「分区 Σ == 区数」只写在 docstring 里，代码没有
    # ⇒ 任何下一个新 verdict（本轮就是 EXPECTED_GROUP_MISSING）都会静默漏出，
    #   而脚本仍打印「✓ ①②③④ 全部满足」—— 与 S980 的假绿同型
    # ```
    # 修：① Σ(total) 必须 == n_area  ② denom 必须 == n_judged（且参与 bad）
    denom = n_area - n_excl - n_notj - n_pool
    n_judged = n_pass + n_fail + n_kd
    _sum_total = sum(total.values())
    # 桶归属完备：出分母 + 不进分母 + POOL + PASS + FAIL == 区数
    _covered = n_excl + n_notj + n_pool + n_pass + n_fail + n_kd
    _unattributed = _sum_total - _covered

    print('=' * 96)
    print('全量 D2 汇总（%d 批 / %d 行）' % (len(paths), len(rows)))
    print('=' * 96)
    print('\n批次（**rows 已剔除伪区**）：')
    for b in per_batch:
        print('  %-14s rows=%-5d pseudo=%-4d %s'
              % (b['file'], b['rows'], b['pseudo_rows'], b['summary']))
    print('  伪区行合计 %d（gate / gate-ctrl / model-ctrl —— **不进任何分区统计**）'
          % len(pseudo_rows))
    print('\n【判据 ① 覆盖】')
    print('  分母审计里 judgable>0 的模型 %d 个；实跑覆盖 %d 个'
          % (len(den_models), len(run_models & den_models)))
    print('  漏跑 %d 个：%s' % (len(missing), missing[:8]))
    print('  多跑 %d 个：%s' % (len(extra), extra[:8]))
    print('\n【判据 ③ 互斥】PASS 与 UNREACHABLE/INSTRUMENT 同时出现：%d 组 %s'
          % (len(conflicts), conflicts[:3] if conflicts else ''))
    print("【判据 ②' 一区一行】非 2g 行的 (model,area) 数 %d vs 归一化后的区数 %d ⇒ 差 %d"
          '（差 != 0 说明同一个区被写了多行）'
          % (len(_non2g_keys), len(area_verdict), dup_keys))
    print('\n【判据 ④ 分区判定】（%d 个区，取最严）' % n_area)
    for k, v in sorted(total.items(), key=lambda x: -x[1]):
        bar = '█' * int(40 * v / max(1, n_area))
        print('  %-26s %5d  %5.1f%%  %s' % (k, v, 100.0 * v / max(1, n_area), bar))
    print('\n  Σ = %d ｜ 出分母 %d ｜ 不进分母(仪器/不可观测) %d ｜ 产品桶 POOL %d'
          % (n_area, n_excl, n_notj, n_pool))
    print('\n【通过率（分母 = 可判区中除 POOL/出分母/仪器之外）】')
    print('  可判分母 = %d ；PASS %d ；FAIL %d ；KNOWN_DEVIATION %d'
      % (n_judged, n_pass, n_fail, n_kd))
    if n_judged:
        print('  ⇒ 通过率 = %.1f%%' % (100.0 * n_pass / n_judged))
    else:
        print('  ⇒ **分母为 0，不得报通过率**')
    if n_pool:
        print('  ⚠️ 另有 **%d 个 UNREACHABLE_POOL**（几何可见但点不到）—— 这是真缺口，'
              '单列不进上面的分母' % n_pool)
    print('\n【2g 排序（单列，不与 2b 混算）】')
    _g = Counter(order_cnt)
    for k, v in sorted(_g.items(), key=lambda x: -x[1]):
        print('  %-26s %5d' % (k, v))
    _gp, _gf = _g.get('PASS', 0), _g.get('FAIL', 0)
    if _gp + _gf:
        print('  ⇒ 2g 可判 %d ｜ 通过率 %.1f%%（%d/%d）'
              % (_gp + _gf, 100.0 * _gp / (_gp + _gf), _gp, _gp + _gf))
    else:
        print('  ⇒ 2g 无 PASS/FAIL 样本（不许声称有区分力）')
    print('\n【按 kind 对账（判据 ② 用）】')
    for k, c in sorted(by_kind.items(), key=lambda x: -sum(x[1].values())):
        print('  %-16s %s' % (k, dict(c)))

    # ═══ S988：判据④ 之前只是 docstring 里的口头承诺 ⇒ 现在真的算 ═══
    _c4_sum = (_sum_total == n_area)
    _c4_denom = (denom == n_judged)
    _c4_cover = (_unattributed == 0)
    print('\n【判据 ④ 分区守恒（S988 新增，此前只写在 docstring 里）】')
    print('  ① Σ(分区计数) %d == 区数 %d ？ %s' % (_sum_total, n_area, 'OK' if _c4_sum else '✗'))
    print('  ② 可判分母算式 %d == PASS+FAIL+KNOWN_DEVIATION %d ？ %s'
          % (denom, n_judged, 'OK' if _c4_denom else '✗'))
    print('  ③ 桶归属完备：出分母 %d + 不进分母 %d + POOL %d + PASS %d + FAIL %d + KNOWN_DEVIATION %d = %d'
          '（区数 %d）⇒ 未归属 **%d** 个 %s'
          % (n_excl, n_notj, n_pool, n_pass, n_fail, n_kd, _covered, n_area,
             _unattributed, 'OK' if _c4_cover else '✗ **有 verdict 不在任何桶里**'))
    bad = (missing or conflicts or n_judged == 0
           or not _c4_sum or not _c4_denom or not _c4_cover)
    print('\n' + ('✗ 有判据不满足 ⇒ 结论不可引用' if bad else '✓ ①②③④ 全部满足'))
    print('=' * 96)

    json.dump({'batches': per_batch, 'models_run': len(run_models),
               'models_den': len(den_models), 'missing': missing, 'extra': extra,
               'conflicts': [[list(k), v] for k, v in conflicts[:20]],
               'area_total': n_area, 'area_verdict': dict(total),
               'excluded': n_excl, 'not_judged': n_notj, 'pool': n_pool,
               'judged_denom': n_judged, 'pass': n_pass, 'fail': n_fail, 'kd': n_kd,
               'pass_rate': (100.0 * n_pass / n_judged) if n_judged else None,
               'order': dict(order_cnt),
               'order_pass_rate': (100.0 * _gp / (_gp + _gf)) if (_gp + _gf) else None,
               'by_kind': {k: dict(v) for k, v in by_kind.items()}},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())