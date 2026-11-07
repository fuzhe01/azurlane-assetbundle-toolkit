#!/usr/bin/env python3
"""S483 修 check_js_in_py.py 的误报：Python 三引号块（含 `global ws`）被当 JS 检。

## 误报实证
```
interact_verify.py 块1 (L40~L68) FAIL: `global ws` → SyntaxError: Unexpected identifier 'ws'
⇒ 那是 **Python 代码**（`global ws` 是 python 语句）
⇒ 我的粗筛用了 `return` 关键词，而 python 也有 `return` ⇒ 漏过
```

## 更可靠的判据（三层，任一命中就判为 Python、不检）
```
① 行首出现 python 专属语句：global/nonlocal/import/from/def/class/elif/except/with/lambda
② 出现 python 专属语法：`elif `、`except `、`try:`、`NONE`、`True/False/None` 单独成词、
   `range(`、`print(`、`len(`、`enumerate(`、`subprocess.`、`sys.`、`os.`、`io.open`
③ JS 强特征**必须存在**：`function`/`=>`/`const `/`let `/`var `/`window.`/`document.`
   （python 里这些几乎不会同时出现）
⇒ 只有 ③ 成立且 ①② 都不成立，才判为 JS
```
"""
import hashlib
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\check_js_in_py.py'

PY_HEADS = ('global ', 'nonlocal ', 'import ', 'from ', 'def ', 'class ',
            'elif ', 'except ', 'else:', 'with ', 'assert ', 'for ',
            'while ', 'if __name__')
PY_TOKENS = ('subprocess.', 'sys.exit', 'sys.path', 'os.path', 'os.environ',
             'io.open', 'json.load', 'print(', 'range(', 'len(', 'enumerate(',
             '.append(', 'None', 'True', 'False', 'f"', "f'")
JS_TOKENS = ('function', '=>', 'const ', 'let ', 'var ', 'window.',
             'document.', 'new ', 'await ', 'async ')


def is_js(js):
    s = js.strip()
    if not s:
        return False
    # ① python 专属行首
    for l in s.split('\n'):
        st = l.strip()
        if any(st.startswith(h) for h in PY_HEADS):
            return False
    # ② python 专属 token
    pyhits = sum(1 for t in PY_TOKENS if t in s)
    if pyhits >= 2:
        return False
    # ③ JS 强特征
    js_hits = sum(1 for t in JS_TOKENS if t in s)
    return js_hits >= 2


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S483' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    old = """        # 粗筛：含 JS 特征才检（避免把 python docstring 当 JS）
        if not any(k in js for k in ('function', '=>', 'const ', 'let ', 'var ',
                                     'window.', 'return ')):
            continue"""
    new = """        # S483 三层判据：先排除 python 专属，再要求 JS 强特征 ≥2（替换旧的单层粗筛）
        if not is_js(js):
            print('  块%d (L%d~L%d): 跳过（判为 Python/非JS）' % (n, a + 2, b))
            continue"""

    HELPER = '''

PY_HEADS = ('global ', 'nonlocal ', 'import ', 'from ', 'def ', 'class ',
            'elif ', 'except ', 'else:', 'with ', 'assert ', 'for ',
            'while ', 'if __name__')
PY_TOKENS = ('subprocess.', 'sys.exit', 'sys.path', 'os.path', 'os.environ',
             'io.open', 'json.load', 'print(', 'range(', 'len(', 'enumerate(',
             '.append(', 'None', 'True', 'False')
JS_TOKENS = ('function', '=>', 'const ', 'let ', 'var ', 'window.',
             'document.', 'new ', 'await ', 'async ')


def is_js(js):
    """S483 判是否为 JS（避免把 python 三引号块交给 node --check）。"""
    s = js.strip()
    if not s:
        return False
    for l in s.split(chr(10)):
        st = l.strip()
        if any(st.startswith(h) for h in PY_HEADS):
            return False
    if sum(1 for t in PY_TOKENS if t in s) >= 2:
        return False
    return sum(1 for t in JS_TOKENS if t in s) >= 2

'''

    if old not in text.replace('\r\n', '\n'):
        print('FAIL: 粗筛锚点未找到')
        return 1
    text = text.replace(old.replace('\n', nl), new.replace('\n', nl), 1)

    # 在 def check_file 之前插 helper
    anchor = 'def check_file('
    if anchor not in text:
        print('FAIL: check_file 锚点未找到')
        return 1
    text = text.replace(anchor, HELPER.replace('\n', nl).lstrip('\r\n') + anchor, 1)

    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK added is_js three-layer filter')
    return 0


if __name__ == '__main__':
    sys.exit(main())