#!/usr/bin/env python3
"""S630 查 carry 派发 bug：`state_set` 与 `no_param_write` 共用分支，但后者签名不同。

## 错误（S629 抽样实测）
```
B-NOPARAM-067/068  ERROR: run_no_param_write() got an unexpected keyword argument 'carry'
⇒ 我在 S571 给派发点加了 `carry=_carry`，
   但那条 if 覆盖 `('state_set', 'no_param_write')` **两种类型**
   ⇒ no_param_write 的签名不接受 carry ⇒ TypeError ⇒ ERROR
⇒ 这是我的 bug，不是产品问题
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S630 carry 派发点与两个 runner 的签名')
    print('=' * 88)
    for i, l in enumerate(lines):
        st = l.strip()
        if 'def run_state_set' in st or 'def run_no_param_write' in st:
            print('  签名 L%-5d %s' % (i + 1, st[:100]))
    print('')
    for i, l in enumerate(lines):
        st = l.strip()
        if 'carry' in st or "'state_set', 'no_param_write'" in st:
            print('  L%-5d %s' % (i + 1, st[:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())