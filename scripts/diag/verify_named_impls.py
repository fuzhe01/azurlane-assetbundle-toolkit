#!/usr/bin/env python3
"""严格核实「同名实现」不是只在注释里出现（剥注释后计数）。"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def strip_comments(t):
    out = []
    i = 0
    n = len(t)
    q = None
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


js = open(P, encoding='utf-8').read()
code = strip_comments(js)

NAMES = ['checkClickAction', 'setParameterRevert', 'checkReset', 'fillterAction',
         'isActionTriggerAble', 'fixRelationParameter', 'updateRelationValue',
         'addRelationComData', 'clearRelationValue', 'getRelationParameterList',
         'setParameterValue', 'setTargetValue', 'fixParameterTargetValue',
         'getParameter', 'loadData', 'saveData', 'setAbleWithFlag',
         'onListenerEvent', 'onEventCallback', 'getChangeCheckName',
         'changeParameComAble', 'IsTouchAble', 'dispose']

bad = []
print('=' * 80)
print('同名实现：剥注释后在代码里的出现次数')
print('=' * 80)
for name in NAMES:
    c = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(name) + r'(?![A-Za-z0-9_])', code))
    t = js.count(name)
    flag = '✅' if c > 0 else '✗ 只在注释/不存在'
    if c == 0:
        bad.append(name)
    print('  %-24s 代码 %-3d  全文 %-3d  %s' % (name, c, t, flag))
print()
if bad:
    print('✗ 需要复核（代码里 0 次）:', bad)
else:
    print('✅ 全部在代码里真实存在')
sys.exit(0 if not bad else 1)
