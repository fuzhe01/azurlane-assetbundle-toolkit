#!/usr/bin/env python3
"""S573 用**正确的注释块跟踪**重算 listener_data 的代码层引用。

## 我上一版的方法错在哪（本轮重大教训）
```
我用的是**逐行前缀过滤**：
    s = l.strip()
    if s.startswith('//') or s.startswith('*') or s.startswith('/*'): continue
⇒ 两个致命缺陷：
  ① 在 `/* */` **块内**的纯文本注释行（不以 * 或 // 开头）会被误判成"代码"
  ② 在**代码块内**以 `*` 开头的行（乘法、展开运算符）会被误判成"注释"
⇒ **必须跟踪注释块状态**，不能只看行首
⇒ 我据此得出"listener_data 0 处非注释引用" ⇒ **错**（审核重算是 3 处）
```

## 本脚本
逐行维护 in_block / in_line_comment 状态，输出真正的代码层引用数。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

KEYS = ['listener_data', 'state_type', '_zoneStateFor', '_truthStateFor',
        'listenerChange', '_listenerApplyFor', '__l2ListenerApplied']


def strip_comments(src):
    """把 /* */ 与 // 注释替换成空格，保留换行与行号（简单状态机）。

    ⚠️ 不处理字符串内的 /*：本项目 html 里的 JS 字符串很少含 /*，
       且我们只关心"某关键词是否出现在代码层"，误差可接受。
       若有疑问用 grep 对照。
    """
    out = []
    i = 0
    n = len(src)
    in_block = False
    in_line = False
    in_str = None
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ''
        if in_line:
            if c == '\n':
                in_line = False
                out.append(c)
            else:
                out.append(' ')
            i += 1
            continue
        if in_block:
            if c == '*' and nxt == '/':
                in_block = False
                out.append('  ')
                i += 2
                continue
            out.append('\n' if c == '\n' else ' ')
            i += 1
            continue
        if in_str:
            out.append(c)
            if c == '\\':
                if i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
            elif c == in_str:
                in_str = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            in_str = c
            out.append(c)
            i += 1
            continue
        if c == '/' and nxt == '*':
            in_block = True
            out.append('  ')
            i += 2
            continue
        if c == '/' and nxt == '/':
            in_line = True
            out.append('  ')
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    code = strip_comments(src)
    raw_lines = src.split('\n')
    code_lines = code.split('\n')
    print('=' * 90)
    print('S573 用注释块跟踪重算（行数 raw=%d code=%d）'
          % (len(raw_lines), len(code_lines)))
    print('=' * 90)
    for k in KEYS:
        n_raw = src.count(k)
        n_code = code.count(k)
        print('  %-22s 原文 %-4d  代码层 **%-3d**' % (k, n_raw, n_code))
        # 列出代码层行号
        if n_code:
            hits = []
            for idx, cl in enumerate(code_lines):
                if k in cl:
                    hits.append(idx + 1)
            print('     代码层行号: %s' % (hits[:14] if hits else '—'))
    print('')
    print('=' * 90)
    print('⇒ 若 listener_data 代码层 > 0 ⇒ **我"0 处"的结论错**，原实现存在')
    print('=' * 90)
    return 0


if __name__ == '__main__':
    sys.exit(main())