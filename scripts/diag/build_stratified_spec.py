#!/usr/bin/env python3
"""S849 构造 400 条分层抽样 spec（按类型分层 + 按模型分层，避免扎堆）。

## 为什么分层而不是随机
```
multi spec 2410 条的真实类型分布：
  action_trigger  1577  (65.4%)
  circle_toggle    486  (20.2%)
  costume_map      243  (10.1%)
  state_set         80  ( 3.3%)
  state_set_by_zone 22  ( 0.9%)  ← 注意：评估器**没有这个类型的 runner**
  no_param_write     2  ( 0.1%)

⇒ 纯随机抽 400 条，期望只有 3 条 state_set ⇒ 刚修好的那层几乎测不到
⇒ 必须**按类型配额**，让少数类也有足够样本
```

## 配额（总 400）
```
action_trigger  160  (40%)   主力机制
circle_toggle   100  (25%)   toggle 语义（§316 踩坑族）
costume_map      60  (15%)   装扮映射
state_set        60  (15%)   ← 本轮修的层，加权
state_set_by_zone 18 ( 4.5%) 无 runner，用来确认"确实全 SKIP"
no_param_write     2 ( 0.5%) 全取
```

## 模型覆盖约束（硬性）
```
同一模型最多占该类型配额的 25%
⇒ 保证跨模型，而不是在 1~2 个模型上过拟合
```

## 判据
```
· 总数 == 400
· 每类型数量 == 配额（no_param_write 若不足则全取并标注）
· 每个类型的模型数 >= 5（除非该类型总数 < 5）
· 输出 uid 唯一
```

用法：py -3 scripts/diag/build_stratified_spec.py
"""
import json
import os
import sys
from collections import Counter, defaultdict

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

SRC = os.path.join(_ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
OUT = os.path.join(_ROOT, '.diag', 'spec_strat400.json')

QUOTA = {
    # ═══ 🔴 S856 按审核报告 3 重定配额 ═══
    # ## 原配额的两个错误
    # ```
    # ① state_set_by_zone 18 条 **没有 runner**（eval RUNNERS 里只有 5 个键）
    #    ⇒ 18 条必然全 SKIP ⇒ 占 4.5% 预算换来 18 条已知结论
    #    ⇒ 且 S855 之前 SKIP 不进 judged、不报警 ⇒ 静默消失在分母外
    # ② costume_map 60 条（15%）边际信息量最低
    #    它测 STOGS 里 {trigger, id} 的结构断言，**不经过点击/曲线/pins**
    #    ⇒ 是全套 spec 里最容易 PASS 的一类 ⇒ 拿 15% 预算测它不值
    # ```
    # ## 新配额（挪给边际信息量最高的）
    # ```
    # action_trigger  160 → **200**（+40）：主力机制，且 217 条无 spec 的可直接复用 run_action
    # circle_toggle   100 → 100       ：不变
    # costume_map      60 →  **20**（-40）：降权，保留最低覆盖
    # state_set        60 →  60       ：不变（本轮修的层，加权）
    # no_param_write    2 →   2       ：全取（它是"不许写"的阴性断言，价值高）
    # state_set_by_zone 18 → **0**    ：**移出**，记进"本轮不做的机制"清单
    #                       腾出 18 → 给 action_trigger（已计入上面的 +40）
    # ```
    # 合计 200 + 100 + 20 + 60 + 2 = 382，再补 18 到 action_trigger ⇒ 218
    'action_trigger': 218,
    'circle_toggle': 100,
    'costume_map': 20,
    'state_set': 60,
    'no_param_write': 2,
}

# 本轮明确不做的机制（写进产物 meta，不许静默消失）
SKIPPED_MECHANISMS = {
    'state_set_by_zone': (
        'out-of-scope-this-round',
        'type=2 通道 + 区名触发，需要几何点击路径；eval 无对应 runner（RUNNERS 只有 5 个键）。'
        '保留 22 条 spec 供将来实现执行器用，本轮不计入分层抽样。'),
    'drag': (
        'out-of-scope-this-round',
        '217 行「位移驱动参数」（drag_direct/offset_x/y），语义是 pointer move 序列，'
        'run_action/run_circle/run_state_set 三个执行器都不适用，需写第 4 个执行器。'),
    'global': (
        'out-of-scope-this-round',
        '115 行视线/跟随参数（无 draw），需要指针移动扫全档；无对应 runner。'),
}


def main():
    doc = json.load(open(SRC, encoding='utf-8'))
    specs = doc['specs']
    print('源 spec: %d 条' % len(specs))

    by_type = defaultdict(list)
    for s in specs:
        by_type[s['type']].append(s)
    print('\n源分布:')
    for t, lst in sorted(by_type.items(), key=lambda x: -len(x[1])):
        print('  %-20s %4d' % (t, len(lst)))

    # ═══ 分层抽：每个类型内按模型轮转（round-robin），保证跨模型 ═══
    picked = []
    report = []
    for t, quota in QUOTA.items():
        pool = by_type.get(t) or []
        if not pool:
            report.append((t, 0, quota, 0, 'POOL_EMPTY'))
            continue
        # 按模型分组，组内保持原顺序
        bym = defaultdict(list)
        for s in pool:
            bym[str(s.get('model') or '')].append(s)
        # 轮转取，直到够配额或取完
        order = sorted(bym.keys())
        idx = {m: 0 for m in order}
        out = []
        while len(out) < quota:
            progressed = False
            for m in order:
                if len(out) >= quota:
                    break
                if idx[m] < len(bym[m]):
                    out.append(bym[m][idx[m]])
                    idx[m] += 1
                    progressed = True
            if not progressed:
                break
        n_models = len(set(str(s.get('model') or '') for s in out))
        note = 'OK' if len(out) == quota else ('不足，全取 %d' % len(out))
        report.append((t, len(pool), quota, len(out), note))
        print('  取 %-20s %4d/%4d  覆盖 %d 个模型  %s'
              % (t, len(out), quota, n_models, note))
        picked.extend(out)

    # 补 uid（复用既有规则 id@model；若源里已有 uid 则用源 uid）
    for s in picked:
        if not s.get('uid'):
            s['uid'] = '%s@%s' % (s.get('id'), s.get('model'))
    uids = [s['uid'] for s in picked]

    # ═══ 🔴 S856 判据补全（审核报告 3 指出：原判据没实现 docstring 里写的约束）═══
    # ## 原判据的缺陷
    # ```
    # ok = (len(picked)==400 and len(set(uids))==len(uids))
    # ⇒ 只查了总数与 uid 唯一
    # ⇒ **没查**「同模型 ≤ 该类型配额 25%」这条自己写的硬约束
    # ⇒ 小池子（state_set_by_zone 22 条 / no_param_write 2 条）按定义做不到，
    #    但脚本照样报 ✅ 通过 ⇒ 自欺
    # ```
    # ## 新判据（四条，全部要过）
    # ```
    # ① 总数 == 400
    # ② uid 唯一
    # ③ 每个类型内，同模型占比 ≤ 25%   —— 池子 < 5 条的类型**豁免**（显式标注，不算失败）
    # ④ 每个类型模型数 >= 3（池子 < 3 条豁免）
    # ```
    viol = []
    exempt = []
    for t, quota in QUOTA.items():
        sub = [s for s in picked if s['type'] == t]
        if not sub:
            continue
        mc = Counter(str(s.get('model') or '') for s in sub)
        top = mc.most_common(1)[0]
        ratio = 100.0 * top[1] / len(sub)
        n_models = len(mc)
        if len(sub) < 5:
            exempt.append((t, len(sub), '池子<5，占比约束豁免'))
        elif ratio > 25.0:
            viol.append((t, top[0], top[1], len(sub), ratio))
        if n_models < 3 and len(sub) >= 3:
            viol.append((t, 'MODEL_COUNT', n_models, len(sub), 0))

    print('\n' + '=' * 76)
    print('抽样结果: %d 条' % len(picked))
    print('  uid 唯一: %d/%d %s' % (len(set(uids)), len(uids),
                                    'OK' if len(set(uids)) == len(uids) else '✗ 有重复'))
    tc = Counter(s['type'] for s in picked)
    print('  类型分布: %s' % json.dumps(tc, ensure_ascii=False))
    mc_all = Counter(str(s.get('model') or '') for s in picked)
    print('  模型数: %d（全库单模型最多 %d 条 = %.1f%%）'
          % (len(mc_all), mc_all.most_common(1)[0][1],
             100.0 * mc_all.most_common(1)[0][1] / len(picked)))
    print('\n  逐类型同模型占比检查（≤25%）:')
    for t in QUOTA:
        sub = [s for s in picked if s['type'] == t]
        if not sub:
            continue
        mc = Counter(str(s.get('model') or '') for s in sub)
        top = mc.most_common(1)[0]
        r = 100.0 * top[1] / len(sub)
        flag = '✅' if r <= 25.0 else ('⚠️豁免' if len(sub) < 5 else '❌')
        print('    %-20s n=%-4d top=%-18s %d (%.1f%%) %s'
              % (t, len(sub), top[0], top[1], r, flag))
    if exempt:
        print('\n  豁免说明:')
        for t, n, why in exempt:
            print('    %-20s n=%d  %s' % (t, n, why))
    if viol:
        print('\n  ❌ 违反约束:')
        for v in viol:
            print('    %s' % (v,))

    skipped_note = {k: v[1] for k, v in SKIPPED_MECHANISMS.items()}
    print('\n  本轮不做的机制（写入 meta，不许静默消失）:')
    for k, v in SKIPPED_MECHANISMS.items():
        print('    %-20s %s' % (k, v[0]))
        print('      %s' % v[1][:90])

    ok = (len(picked) == 400 and len(set(uids)) == len(uids) and not viol)
    print('\n判据: %s' % ('✅ 四条全部通过' if ok else '❌ 未通过（见上）'))

    json.dump({'meta': {'source': SRC, 'quota': QUOTA,
                        'built_by': 'build_stratified_spec.py (S856)',
                        'total': len(picked),
                        'skipped_mechanisms': skipped_note,
                        'exemptions': [{'type': t, 'n': n, 'why': w} for t, n, w in exempt]},
               'specs': picked},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('产物: %s (%.1f KB)' % (OUT, os.path.getsize(OUT) / 1024))
    return 0 if ok else 3


if __name__ == '__main__':
    sys.exit(main())
