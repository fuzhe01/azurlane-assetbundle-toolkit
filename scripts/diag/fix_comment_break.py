#!/usr/bin/env python3
"""修注释里 `*/` 提前闭合导致的语法错误（§311 自查）。

## 事故形态（今天第 2 次）
```
我在注释里写：`搜 setParameterValue*/addParameterValue* 零命中`
                       ^^ 这两个字符 = 注释结束符
⇒ 注释在这里就闭合了，后面的文字变成裸代码 ⇒ SyntaxError: Invalid or unexpected token
⇒ 而 `check_js_balance.py` 的**括号配平**仍然全绿（它不认注释边界）
```

## 修法
```
把 `*/` 改写成 `／*`（全角斜杠）或加空格 `* /`
本处改成「setParameterValue 或 addParameterValue」
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

BAD = '⚠️ 中间 4 环节不覆盖玩家参数：搜 setParameterValue*/addParameterValue* 零命中；'
FIXED = '⚠️ 中间 4 环节不覆盖玩家参数：搜 `setParameterValue` 与 `addParameterValue` 零命中；'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if BAD not in text:
        print('⊘ 锚点不在（可能已修）')
        return 0
    if md5(P) != before:
        print('✗ 写前文件变了，重试')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(BAD, FIXED, 1))
    print(f'✅ 已修   md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
