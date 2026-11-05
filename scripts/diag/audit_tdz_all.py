#!/usr/bin/env python3
"""系统排查「`typeof X` / 直接引用 X」但 X 定义在后面的 TDZ 隐患。

## 为什么必须系统查（已五次踩坑）
```
① paramExec 被 ticker 提前引用                     （§255 时代）
② relRelease 引用后定义的 relClearAll               （§276）
③ _listenerApplyFor 引用 core / paramExec           （§290）
④ play() 里 typeof dragDown（定义在 8786）          （§294）
⑤ loadData 里 typeof relClearAll（定义在 7653）     （§295，审计发现）
```
**共同形态**：函数 A 定义在**早**处，函数体里引用**晚**处定义的 `const/let`；
若 A 在那些变量初始化前被调用 ⇒ TDZ。
`typeof` 守卫不救命：**对 TDZ 中的 const 会抛 ReferenceError**（不是返回 'undefined'）。

## 本工具做法
```
① 收集所有 `const X=` / `let X=` / `function X(` 的**定义行号**
② 收集所有 `typeof X` 和「裸引用 X」的行号与所在函数
③ 判定：若引用行的**最近外层函数定义行** < X 的定义行
   ⇒ **潜在 TDZ**（该函数可能在 X 初始化前被调用）
④ 输出按「风险」排序：同一函数体内 引用早于定义 ⇒ 高；跨函数 ⇒ 需看调用时机
```
"""
import bisect
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = ROOT + r'\gallery_src\index.html'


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


code = strip_comments(open(JS, encoding='utf-8').read())
lines = code.split('\n')

# ① 定义行号
DEFS = {}
for i, l in enumerate(lines):
    for mo in re.finditer(r'(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=', l):
        DEFS.setdefault(mo.group(1), i + 1)
    for mo in re.finditer(r'function\s+([A-Za-z_$][\w$]*)\s*\(', l):
        DEFS.setdefault(mo.group(1), i + 1)

# ② 外层函数（用于判断「同一函数体内引用早于定义」）
FN_START = {}
for i, l in enumerate(lines):
    for mo in re.finditer(r'(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(', l):
        FN_START.setdefault(mo.group(1), i + 1)
    for mo in re.finditer(r'(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(', l):
        FN_START.setdefault(mo.group(1), i + 1)
fn_lines = sorted(FN_START.values())


def enclosing_fn(ln):
    idx = bisect.bisect_right(fn_lines, ln) - 1
    if idx < 0:
        return None, None
    for name, start in FN_START.items():
        if start == fn_lines[idx]:
            return name, start
    return None, fn_lines[idx]


# ③ 找 `typeof X` 与常见裸引用
RISKY = []
for i, l in enumerate(lines):
    ln = i + 1
    for mo in re.finditer(r'typeof\s+([A-Za-z_$][\w$]*)', l):
        nm = mo.group(1)
        d = DEFS.get(nm)
        if not d or d <= ln:
            continue
        fn, fs = enclosing_fn(ln)
        if fs and fs < d:
            RISKY.append(('typeof', nm, ln, d, fn, fs))

print('=' * 100)
print('TDZ 隐患系统排查（`typeof X` 且 X 定义在后）')
print('=' * 100)
print(f'  定义收集 {len(DEFS)} 个；可疑 {len(RISKY)} 处')
print()
if not RISKY:
    print('  ✅ 无「typeof 引用后定义变量」的隐患')
else:
    for kind, nm, ln, d, fn, fs in RISKY:
        print(f'  ⚠️ `typeof {nm}` @ {ln}  而 {nm} 定义 @ {d}')
        print(f'      所在函数: {fn} (定义 @ {fs})')
        print(f'      ⇒ 该函数在 {nm} 初始化前被调用就会抛 ReferenceError')
        print(f'      原文: {lines[ln-1].strip()[:100]}')
        print()

# ④ 附：同一函数体内「引用早于定义」的其它标识符（可能是裸引用）
print('=' * 100)
print('附：同一大函数体内「引用行 < 定义行」的标识符（可能裸引用，非 typeof）')
print('=' * 100)
BIG = [('renderLive2D', 1920)]
susp = []
for fnname, fs in BIG:
    for nm, d in DEFS.items():
        if d <= fs:
            continue
        # 在该函数区间内找对 nm 的引用
        for i in range(fs, min(len(lines), fs + 9500)):
            ln = i + 1
            if ln >= d:
                break
            if re.search(r'(?<![A-Za-z0-9_$.])' + re.escape(nm) + r'\s*\(', lines[i]) \
               or re.search(r'(?<![A-Za-z0-9_$.])' + re.escape(nm) + r'\b(?!\s*:)', lines[i]):
                # 排除定义行自身
                if re.search(r'(?:const|let|var)\s+' + re.escape(nm), lines[i]):
                    continue
                susp.append((nm, ln, d, lines[i].strip()[:88]))
                break
if susp:
    for nm, ln, d, txt in susp[:40]:
        print(f'  {nm:<26} 引用@{ln:<6} 定义@{d:<6} {txt[:70]}')
    print(f'\n  共 {len(susp)} 个（需人工看是否在异步/守卫下才调用）')
else:
    print('  ✅ 无')
