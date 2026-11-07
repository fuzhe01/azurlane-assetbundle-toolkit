#!/usr/bin/env python3
"""S539 查审核点名的 5 条「规格自身错」的实际内容（修的依据）。

## 审核上轮点名的 5 条
```
B-CMAP-003 / B-CMAP-006 / B-CMAP-009   （costume_map）
B-STATESET-076                         （state_set）
B-CIRCLE-OFF-002                       （circle_toggle，本轮已 PASS？）
⇒ 本轮实测 FAIL 里又出现了 B-CMAP-003/006/009/012/015、B-STATESET-034/028/075/076
```

## 本脚本只读 spec，不跑浏览器
```
对每条：打印 type / model / param / expect / source（真源引证行号）
⇒ 判断是"规格期望错"还是"产品错"
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
IDS = ['B-CMAP-003', 'B-CMAP-006', 'B-CMAP-009', 'B-CMAP-012',
       'B-CMAP-015', 'B-STATESET-034', 'B-STATESET-028',
       'B-STATESET-075', 'B-STATESET-076', 'B-ACTION-008', 'B-ACTION-009',
       'B-ACTION-010', 'B-ACTION-011']


def main():
    d = json.load(open(SPEC, encoding='utf-8'))
    sp = d.get('specs') or []
    print('=' * 88)
    print('S539 审核点名 / 本轮 FAIL 的规格内容')
    print('=' * 88)
    for want in IDS:
        hits = [s for s in sp if str(s.get('id')) == want]
        if not hits:
            print('\n%s: **spec 里找不到**' % want)
            continue
        for s in hits[:2]:
            print('\n%s (%s)' % (want, s.get('type')))
            for k in ('model', 'param', 'trigger', 'expect', 'expect_kind',
                      'row_id', 'source', 'note'):
                v = s.get(k)
                if v is not None:
                    print('  %-12s %s' % (k, json.dumps(v, ensure_ascii=False)[:170]))
    print('')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())