#!/usr/bin/env python3
"""查明第 2 层 9 条「硬不匹配」是否为误报：这些 impl 的定义位置与真正的外层函数。"""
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

TARGETS = ['l2dRevertStart', 'clickArmed', 'gyroTable', 'relMove', '_timingOf',
           '_reactPosRows', '_flagOn', 'fireTrigger', 'onMove', '_truthStateFor']

print('=' * 86)
print('第 2 层 9 条「硬不匹配」复核：impl 的真实定义位置')
print('=' * 86)

for impl in TARGETS:
    pat = r'(?:const|let|function)\s+' + re.escape(impl) + r'\s*(?:=|\()'
    m = re.search(pat, code)
    if not m:
        print(f'  {impl:<18} 无定义')
        continue
    line = code[:m.start()].count('\n') + 1
    # 真正的「外层函数」：向上找 `function renderLive2D` 或类似的大函数边界
    before = code[:m.start()]
    outer = None
    for om in re.finditer(r'function\s+(\w+)\s*\(', before):
        outer = (om.group(1), before[:om.start()].count('\n') + 1)
    # 也找 renderLive2D 之前的 IIFE 边界
    print(f'  {impl:<18} 定义在第 {line} 行；最近的外层具名函数: {outer}')

print()
print('=' * 86)
print('结论：这些 impl 若都定义在同一个大函数（如 renderLive2D）体内，')
print('      则「def-top」是误报 —— 它们都在每帧 stateApply 的同一作用域，')
print('      判据应该看「是否被 stateApply 调用」而不是「定义在哪」。')
print('=' * 86)
