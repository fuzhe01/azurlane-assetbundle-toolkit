#!/usr/bin/env python3
"""核实审计指出的「同名匹配假阳性」：`getParameter` / `step` 是否真是真源那个函数。"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(open(P, encoding='utf-8').read())

for name in ('getParameter', 'step', 'addRelationComData', 'clearRelationValue',
             'fixRelationParameter', 'getRelationParameterList', 'IsTouchAble',
             'changeParameComAble', 'checkUpdateParameterNum', 'saveData', 'loadData',
             'onListenerEvent', 'getChangeCheckName'):
    hits = []
    for mo in re.finditer(r'(?<![A-Za-z0-9_])' + re.escape(name) + r'(?![A-Za-z0-9_])', code):
        a = max(0, mo.start() - 45)
        b = min(len(code), mo.end() + 35)
        hits.append(code[a:b].replace('\n', ' ').strip())
    print(f'\n=== {name}  ({len(hits)} 处) ===')
    for h in hits[:5]:
        print(f'   …{h[-78:]}…' if len(h) > 78 else f'   {h}')
