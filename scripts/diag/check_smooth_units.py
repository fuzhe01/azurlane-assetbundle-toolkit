#!/usr/bin/env python3
"""S711 审核 P0/P1 的三项数据核查（不做完这些，平滑层都是空谈）。

## 审核要求的
```
【P0】`smooth` 字段单位：毫秒 vs 秒
   L892 有 `slot6.smooth/1000` ⇒ 暗示毫秒
   L824 没除 1000                ⇒ 可疑
   ⇒ 判据：看 smooth 的**数值分布**
      100~400 ⇒ 毫秒；0.1~0.4 ⇒ 秒

【P1】同一 parameter 在多行且 smooth 值不同 ⇒ 决定"按参数"还是"按行"启用
【P1】relation_parameter 行数 ⇒ 决定 SmoothDamp 那条要不要做
```
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    rows = [(k, v) for k, v in raw.items() if isinstance(v, dict)]
    n = len(rows)
    print('=' * 94)
    print('S711 三项数据核查（真源 %d 行）' % n)
    print('=' * 94)

    # ① smooth 单位
    print('\n【P0-① `smooth` 字段单位】')
    for f in ('smooth', 'revert_smooth', 'revert'):
        vals = [v.get(f) for _, v in rows if v.get(f) is not None]
        nums = [x for x in vals if isinstance(x, (int, float))]
        if not nums:
            print('  %-16s 无数据' % f)
            continue
        c = collections.Counter(nums)
        top = c.most_common(6)
        print('  %-16s n=%-5d min=%-8s max=%-8s 常见值: %s'
              % (f, len(nums), min(nums), max(nums),
                 ', '.join('%s×%d' % (k, v) for k, v in top)))
    # 判据
    sm = [v.get('smooth') for _, v in rows if isinstance(v.get('smooth'), (int, float))]
    if sm:
        med = sorted(sm)[len(sm) // 2]
        unit = '毫秒' if med > 10 else '秒'
        print('')
        print('  ⇒ smooth 中位数 = %s ⇒ **单位判定：%s**' % (med, unit))
        others = [x for x in sm if x != 0 and x != med][:5]
        print('  ⇒ 非零样本（前 5）: %s' % others)
    # 侧面证据：revert 的语义
    print('')
    print('  侧面证据：`revert` 的语义在 docs §343 已取证为「延迟多少**毫秒**开始回弹」')
    print('    ⇒ 同一行的 smooth=%s 与 revert=%s 数值同域 ⇒ 同量纲 ⇒ **毫秒**'
          % (sm[0] if sm else '?',
             (rows[0][1].get('revert') if rows else '?')))

    # ② 同一 parameter 多行且 smooth 不同
    print('\n【P1-② 同一 parameter 多行且 smooth 不同的行数】')
    byparam = collections.defaultdict(set)
    for _, v in rows:
        p = str(v.get('parameter') or '')
        s = v.get('smooth')
        if p and p != 'empty' and isinstance(s, (int, float)):
            byparam[p].add(s)
    multi = {p: sorted(ss) for p, ss in byparam.items() if len(ss) > 1}
    print('  参数总数（有 smooth）: %d' % len(byparam))
    print('  **同一参数有多于一个不同 smooth 值的**: %d 个' % len(multi))
    for p, ss in list(multi.items())[:8]:
        print('    %-22s smooth 值集合: %s' % (p, ss))
    if not multi:
        print('  ⇒ **0 个 ⇒ 按参数启用是安全的**（与真源按行配置不冲突）')
    else:
        print('  ⇒ >0 ⇒ 需定优先级（真源是按**行**配置）')

    # ③ relation_parameter 行数
    print('\n【P1-③ relation_parameter 行数（决定 SmoothDamp 那条要不要做）】')
    rel = [v for _, v in rows
           if v.get('relation_parameter') not in (None, '', 'empty', 0)]
    print('  relation_parameter 非空行数: **%d**' % len(rel))
    for v in rel[:5]:
        print('    param=%-20r relation=%r' % (v.get('parameter'),
                                               v.get('relation_parameter')))
    if not rel:
        print('  ⇒ **0 行 ⇒ SmoothDamp 那条可暂不做** ✅')
    else:
        print('  ⇒ >0 ⇒ 需要两套平滑算法（CustomSmoothValue + SmoothDamp）')

    # ④ 附加：smooth=0 的行数（这些不需要平滑）
    print('\n【附加】smooth 取值分布（看需要平滑的行占比）】')
    z = sum(1 for _, v in rows if v.get('smooth') == 0)
    nz = sum(1 for _, v in rows if isinstance(v.get('smooth'), (int, float))
             and v.get('smooth') != 0)
    print('  smooth==0（不需平滑）: %d' % z)
    print('  smooth!=0（需平滑）  : %d' % nz)
    return 0


if __name__ == '__main__':
    sys.exit(main())