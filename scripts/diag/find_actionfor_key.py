#!/usr/bin/env python3
"""S654 查 onUp 作用域里正确的皮肤 key 变量名（S651 用了 sk.key ⇒ 空）。

## 决定性（S653）
```
`__l2SkinKey()` → ''        （出口本身在 onUp 时拿不到）
`actionFor(sk.key, ...)` → null
`KEY2ROWS_CACHE['']` → 空
⇒ S651 里我写的 `sk.key` 在 onUp 作用域**不是当前皮肤**（或根本不可见）
```
## 要找的
```
onUp 里 `actionFor(...)` 是怎么调的（它成功了 ⇒ 它用的 key 是对的）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S654 actionFor 的定义 + 调用点（看它们用什么 key）')
    print('=' * 92)
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith('//') or st.startswith('*'):
            continue
        if 'actionFor' in l:
            print('  %5d | %s' % (i + 1, l[:104]))
    print('')
    print('[skinKey 出口]')
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith('//') or st.startswith('*'):
            continue
        if '__l2SkinKey' in l or 'skinKey' in l.lower() and 'const' in st:
            print('  %5d | %s' % (i + 1, l[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())