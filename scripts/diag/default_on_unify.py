#!/usr/bin/env python3
"""§319d：把治本路径设为**默认**（`?unify=0` 可回退）。

## 为什么现在能改默认
```
verify_unify.py 7/7：核心判据「默认 25.21 vs unify 25.21（差 0.00）」
WF-16 13 步通过 / 只失败既存第 6 步 ⇒ 零回归
⇒ 治本路径已验证充分，可以成为默认
```

## 改法
```
- const _unify=/[?&]unify=1/.test(location.search);
+ const _unify=!/[?&]unify=0/.test(location.search);   // 默认开，?unify=0 回退
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = "    const _unify=/[?&]unify=1/.test(location.search);"
NEW = ("    /* §319d：治本路径已设为**默认**。`?unify=0` 可回退到旧直写路径（保留一个版本）。\r\n"
       "       依据：`verify_unify.py` 7/7（核心判据 默认 25.21 vs unify 25.21 差 0.00）\r\n"
       "       + WF-16 13 步通过（只失败既存第 6 步）⇒ 零回归。 */\r\n"
       "    const _unify=!/[?&]unify=0/.test(location.search);")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_unify=!/[?&]unify=0/' in text:
        print('⊘ 已是默认')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已设为默认  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())