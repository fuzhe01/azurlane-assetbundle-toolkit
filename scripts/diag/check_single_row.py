#!/usr/bin/env python3
"""S733 审核 P0-③：按「(模型, 参数) 二元组」判"单行参数"（Q2 判 (c) 的前提）。

## 审核的理由（比我的更硬）
```
`touch_drag1` 有 12 个 smooth 值（10/20/35/50/75/80/100/150/180/200/700/3000）
⇒ 跨度 **300 倍** ⇒ 取错行行为差 300 倍
⇒ (b) 取最小/最大 **两种都不对**（真源是"哪行触发用哪行的值"）
⇒ (c) "只对单行参数启用"是风险最小的降级，但**"单行"必须按 (模型, 参数) 判**
   ⇒ 同一参数在不同模型行数可能不同 ⇒ 只按参数名判会漏
```

## 本脚本
```
① 按 (模型, 参数) 统计行数与 smooth 值集合
② 输出"单行参数"与"多行参数"的数量（按二元组）
③ 与"只按参数名判"对比，量化差异（证明审核的担心是对的）
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')


def main():
    mp = json.load(open(MAP, encoding='utf-8'))
    print('=' * 94)
    print('S733 "单行参数"判据：必须按 (模型, 参数) 二元组')
    print('=' * 94)
    print('  map 里模型数: %d' % len(mp))

    # ① 按 (模型, 参数) 二元组
    pair_rows = collections.defaultdict(list)   # (model,param) -> [smooth...]
    by_param = collections.defaultdict(set)     # param -> {smooth...}  （只按参数名）
    all_rows = 0
    for model, rows in mp.items():
        for r in (rows or []):
            p = str(r.get('param') or '')
            s = r.get('smooth')
            if not p or p == 'empty' or not isinstance(s, (int, float)):
                continue
            pair_rows[(model, p)].append(s)
            by_param[p].add(s)
            all_rows += 1

    pairs = len(pair_rows)
    single = [k for k, v in pair_rows.items() if len(set(v)) == 1]
    multi = [k for k, v in pair_rows.items() if len(set(v)) > 1]
    print('')
    print('【按 (模型, 参数) 二元组】')
    print('  参与统计的行: %d' % all_rows)
    print('  二元组总数: %d' % pairs)
    print('  ✅ 单行（该组内 smooth 唯一）: **%d**（%.1f%%）'
          % (len(single), 100.0 * len(single) / max(1, pairs)))
    print('  ⚠️ 多行（该组内 smooth 有多值）: **%d**（%.1f%%）'
          % (len(multi), 100.0 * len(multi) / max(1, pairs)))

    print('')
    print('【只按参数名判（错误做法，用于量化差异）】')
    psingle = [p for p, ss in by_param.items() if len(ss) == 1]
    pmulti = [p for p, ss in by_param.items() if len(ss) > 1]
    print('  参数名总数: %d' % len(by_param))
    print('  单值参数名: %d' % len(psingle))
    print('  多值参数名: %d' % len(pmulti))

    # ② 量化差异：只按参数名会误判多少
    print('')
    print('=' * 94)
    print('差异量化（证明审核的担心成立）')
    print('=' * 94)
    # 同一个参数名 p，在模型 A 是单值、在模型 B 是多值
    diff = []
    for p, ss in by_param.items():
        models_with_p = [m for (m, pp) in pair_rows.keys() if pp == p]
        s_multi = sum(1 for m in models_with_p
                      if len(set(pair_rows[(m, p)])) > 1)
        s_single = sum(1 for m in models_with_p
                       if len(set(pair_rows[(m, p)])) == 1)
        if s_multi > 0 and s_single > 0:
            diff.append((p, s_single, s_multi))
    print('  同一参数「在某模型单值、在某模型多值」的: **%d** 个' % len(diff))
    for p, a, b in diff[:10]:
        print('    %-24s 单值模型 %d 个 / 多值模型 %d 个' % (p, a, b))
    print('')
    if diff:
        print('  ⇒ **必须按 (模型, 参数) 判**：只按参数名会把这些参数整批排除')
        print('     （或整批纳入 ⇒ 多值模型上取错 smooth ⇒ 行为差最多 300 倍）')
    else:
        print('  ⇒ 无差异 ⇒ 只按参数名也安全（但为稳健仍建议按二元组）')

    # ③ 输出可用清单规模
    print('')
    print('=' * 94)
    print('(c) 方案可用清单规模')
    print('=' * 94)
    print('  「单行」二元组（可用 c 方案启用平滑）: %d' % len(single))
    print('  「多行」二元组（保持现状，不做平滑）: %d' % len(multi))
    print('  ⇒ 覆盖率 = %.1f%%（在不改 put 签名的前提下）'
          % (100.0 * len(single) / max(1, pairs)))
    # 样例
    print('')
    print('  单行样例（前 8）:')
    for m, p in single[:8]:
        print('    %-22s %-20s smooth=%s' % (m, p, pair_rows[(m, p)][0]))
    print('  多行样例（前 8）:')
    for m, p in multi[:8]:
        print('    %-22s %-20s smooth=%s' % (m, p, sorted(set(pair_rows[(m, p)]))))
    return 0


if __name__ == '__main__':
    sys.exit(main())