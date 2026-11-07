#!/usr/bin/env python3
"""S464b 按行号给 scan_one 加返回值保护（不改 JS，只改 Python 侧收尾）。

## 崩溃实证
```
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
⇒ `return json.loads(r)` 在 r 为空串/None 时抛
⇒ **一个模型页面没就绪 ⇒ 整轮 264 模型的长跑全废**
```

## 最小修法
```
不重试（避免复制那段长 JS），只做**保护**：
  空返回 / 非 JSON / 解析失败 ⇒ 返回 {'err': ...}
调用方已有 `if 'err' in d: continue` 分支 ⇒ 该模型被跳过并打印，整轮继续
⇒ 从"一个模型崩掉整轮"变成"一个模型被跳过"
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_costume_by_range.py'
Q3 = chr(34) * 3   # 三引号（本脚本里绝不出现在字符串里）

NEW_LINES = [
    '    # S464b 健壮性：`json.loads("")` 会抛 JSONDecodeError',
    '    #   实证（job pwsh-804e53ec1e50497e 崩在这）：一个模型页面没渲染好',
    '    #   ⇒ 整轮 264 模型的长跑全废（日志只有 Chrome 残留提示）',
    '    #   修法：保护式返回 {"err": ...}，调用方已有 `if "err" in d: continue`',
    '    try:',
    '        if isinstance(r, str) and r.strip().startswith("{"):',
    '            return json.loads(r)',
    '    except Exception as e:  # noqa: BLE001',
    '        return {"err": "JSONERR:%s" % str(e)[:70]}',
    '    return {"err": "EMPTY_RETURN" if not r else "BAD_SHAPE:%r" % (str(r)[:40],)}',
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S464b' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.strip() == 'return json.loads(r)':
            si = i
            break
    if si is None:
        print('FAIL: cannot find `return json.loads(r)`')
        return 1
    print('replace L%d' % (si + 1))
    lines[si:si + 1] = NEW_LINES

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())