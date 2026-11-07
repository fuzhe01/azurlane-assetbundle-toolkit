#!/usr/bin/env python3
"""S485 修 ev() 的诊断出口：现在只回 `exceptionDetails.text`（= "Uncaught"），
真正的错误信息在 `exceptionDetails.exception.description`，被丢掉了。

## 为什么必须修（这是本轮反复瞎猜的根因）
```python
# 现状（L66）
if r.get('exceptionDetails'):
    return 'EVALERR ' + str(r['exceptionDetails'].get('text'))[:180]
    #                                    ^^^^^^ 只有 "Uncaught"
# CDP 结构：exceptionDetails = {
#   text: "Uncaught",                       ← 只有这一级是空的
#   exception: { description: "TypeError: ... at ..." }   ← **真正的原因在这里**
#   lineNumber, columnNumber, scriptId, url
# }
⇒ 我连续三次看到 "EVALERR Uncaught" 什么都判不出来，只能瞎猜
   （猜过：作用域冲突 / idleSet 用法 / 括号不配平 —— 全是猜）
⇒ 修法：把 description + lineNumber + columnNumber 一起打出来
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'

OLD = """def ev(e, tmo=120):
    r = cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}, tmo)
    if r.get('exceptionDetails'): return 'EVALERR ' + str(r['exceptionDetails'].get('text'))[:180]
    return r.get('result', {}).get('value')"""

NEW = """def ev(e, tmo=120):
    r = cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}, tmo)
    if r.get('exceptionDetails'):
        # S485 `text` 只有 "Uncaught"；真正原因在 exception.description
        #   + lineNumber/columnNumber 定位到嵌入 JS 的行
        d = r['exceptionDetails'] or {}
        exc = d.get('exception') or {}
        desc = str(exc.get('description') or '')[:400]
        ln = d.get('lineNumber')
        col = d.get('columnNumber')
        return ('EVALERR %s | line=%s col=%s | %s'
                % (str(d.get('text'))[:60], ln, col, desc))
    return r.get('result', {}).get('value')"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S485' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: ev() anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK ev() now reports exception.description + line/col')
    return 0


if __name__ == '__main__':
    sys.exit(main())