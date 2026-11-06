#!/usr/bin/env python3
"""修 §322 的热修：把误写进 Python 的 JS 注释 `/* */` 改成 `#`。

## 事故
```
我生成补丁时用了 `/* §322：... */ budget=240`
⇒ 那是 **JavaScript** 注释语法，写进 `interact_verify.py`（Python）⇒ SyntaxError
   `SyntaxError: invalid character '§' (U+00A7)`
⇒ **又一次「两种语言的注释混用」**（今天同类：JS 的 `*/` 提前闭合注释）
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

IV = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'

BAD = ("/* §322：150 → 240。WF-16 连跑前 3 步后 Chrome 资源紧张，"
       "实测 150.3s 仍未就绪（单跑只要 ~41s） */ budget=240")
GOOD = "# §322：150 -> 240。WF-16 连跑前 3 步后 Chrome 资源紧张，实测 150.3s 仍未就绪（单跑只要 ~41s）\n    _ok, _secs, _last = None, None, None  # placeholder"


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(IV)
    t = io.open(IV, encoding='utf-8', newline='').read()
    if BAD not in t:
        print('⊘ 不需要修')
        return 0
    # 只把内联的 /* */ 注释去掉，保留 budget=240
    FIXED = "# §322: 150 -> 240（WF-16 连跑前 3 步后 Chrome 资源紧张，实测 150.3s 仍未就绪；单跑只要 ~41s）budget=240"
    t2 = t.replace(BAD, FIXED, 1)
    if md5(IV) != before:
        print('✗ 写前变了')
        return 2
    io.open(IV, 'w', encoding='utf-8', newline='').write(t2)
    print(f'✅ 已修  md5 {before} → {md5(IV)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())