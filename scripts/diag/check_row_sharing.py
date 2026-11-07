#!/usr/bin/env python3
"""S549 核实：是否**多个模型的 ship_l2d_id 列表都包含同一个 row id**。

## 待查（这是归属错配的最终根因候选）
```
spec.model='ankeleiqi_3' 引用了 row 19903222
而 row 19903222 的 ship_skin_id=199041（qiershazhi_2）
⇒ 若 ankelejqi_3 的 ship_l2d_id 列表**也包含** 19903222
   ⇒ 那 row 被**两个模型共享** ⇒ 生成器按列表取行 ⇒ 天然会错
```
"""
import json
import os
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
AZ = os.path.join(ROOT, 'inputs', 'azdata')


def main():
    raw = json.load(open(os.path.join(AZ, 'ship_l2d.json'), encoding='utf-8'))
    tpl = json.load(open(os.path.join(AZ, 'ship_skin_template.json'),
                         encoding='utf-8'))

    print('=' * 88)
    print('S549 同一个 row id 被哪些模型共享')
    print('=' * 88)

    PROBES = ['19903222', '19903230', '80503110', '19903235']
    for probe in PROBES:
        owners = []
        for sid, v in tpl.items():
            if not isinstance(v, dict):
                continue
            ids = v.get('ship_l2d_id')
            if not (isinstance(ids, list) and ids):
                continue
            if probe in [str(x) for x in ids]:
                owners.append((sid, v.get('prefab')))
        row = raw.get(probe) or {}
        print('\n  row %s:' % probe)
        print('    真源 ship_skin_id = %r' % row.get('ship_skin_id'))
        print('    含该 id 的模板条目: %s' % (owners if owners else '无'))
        if owners:
            for sid, pf in owners:
                print('       sid=%r prefab=%r' % (sid, pf))

    # 统计：有多少 row 被 2+ 模型共享
    print('')
    print('=== 全库统计：row 被几个模型引用 ===')
    ref = collections.Counter()
    for sid, v in tpl.items():
        if not isinstance(v, dict):
            continue
        ids = v.get('ship_l2d_id')
        if not (isinstance(ids, list) and ids):
            continue
        for x in ids:
            ref[str(x)] += 1
    multi = {k: n for k, n in ref.items() if n > 1}
    print('  被引用 row 总数: %d' % len(ref))
    print('  被 **2+** 模型引用的 row: **%d**' % len(multi))
    if multi:
        print('  前 10: %s' % list(multi.items())[:10])
    single = sum(1 for n in ref.values() if n == 1)
    print('  只被 1 个引用的: %d' % single)

    print('')
    print('=' * 88)
    if multi:
        print('⇒ **存在 row 共享** ⇒ 生成器按 row_ids 取行时，')
        print('   一个 row 会被写进**多个模型的 spec** ⇒ 天然归属错配')
        print('⇒ 正确做法：生成 spec 时再按 `raw[rid].ship_skin_id` **二次过滤**')
        print('   （只保留 ship_skin_id 与本模型 sid 一致的行）')
    else:
        print('⇒ 无 row 共享 ⇒ 需查别的路径')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())