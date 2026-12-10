"""精确排查：找出所有「把 getParameterIndex 返回值当索引用」的地方。

## 为什么重新写
```
上一版正则只找 `getParameterIndex(...) >= 0` 直接判断
但大量代码是：
  const i = core.getParameterIndex(name);
  if (i < 0) return;                 ← 这个判据失效！因为不存在的名字返回 count+n >= 0
  core.setParameterValueByIndex(i, v);  ← 于是写越界
⇒ 必须找出所有「接了返回值 + 判断/使用」的模式
```

## 输出
按「危险等级」分组：
  A. 接了返回值 + 判 < 0 / >= 0 后被用作索引   ← 最危险（会写越界）
  B. 接了返回值直接用作索引（无判据）          ← 危险
  C. 接了返回值但只用于比较/日志              ← 相对安全
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(ROOT, 'gallery_src')

files = [f for f in os.listdir(SRC) if f.endswith(('.js', '.html'))]

# 找所有 `X = ...getParameterIndex(`
ASSIGN = re.compile(r'(?:const|let|var)?\s*(\w+)\s*=\s*[^;=\n]*getParameterIndex\s*\(')

# 变量名 -> [(file, line, source_line)]
assigns = {}
for fn in files:
    p = os.path.join(SRC, fn)
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    for i, l in enumerate(lines, 1):
        t = l.strip()
        if t.startswith(('*', '//', '/*')):
            continue
        for m in ASSIGN.finditer(l):
            v = m.group(1)
            assigns.setdefault(v, []).append((fn, i, t[:100]))

print('=== 承接 getParameterIndex 返回值的变量 ===')
for v in sorted(assigns):
    print('  %-22s %d 处' % (v, len(assigns[v])))

print()
print('=' * 78)
print('A. 危险模式：变量被判 < 0 / >= 0 后又用作索引')
print('=' * 78)

danger = []
for fn in files:
    p = os.path.join(SRC, fn)
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    for i, l in enumerate(lines, 1):
        t = l.strip()
        if t.startswith(('*', '//', '/*')):
            continue
        # 形式1: if (i < 0) / if (i >= 0)
        for v in assigns:
            pat_guard = re.search(r'\b' + re.escape(v) + r'\s*(<|>=|<=|>)\s*0\b', l)
            if pat_guard:
                danger.append((fn, i, t[:110], 'guard %s %s 0'
                               % (v, pat_guard.group(1))))
        # 形式2: 直接用索引（ValueByIndex / MaximumValue / MinimumValue）
        for m2 in re.finditer(r'ValueByIndex\s*\(\s*(\w+)', l):
            v = m2.group(1)
            if v in assigns and not re.search(r'\b' + re.escape(v) + r'\s*<\s*0', l):
                # 同一行没判，看前 3 行
                prev = '\n'.join(lines[max(0, i - 4):i])
                if not re.search(r'\b' + re.escape(v) + r'\s*(<|>=)\s*0', prev):
                    danger.append((fn, i, t[:110], 'use %s (无近期 guard)' % v))

if danger:
    cur = None
    for fn, line, txt, kind in danger:
        if fn != cur:
            print()
            print('--- %s ---' % fn)
            cur = fn
        print('  🔴 L%-6d %s' % (line, txt))
        print('              → %s' % kind)
else:
    print('  （无）')

print()
print('=' * 78)
print('B. 汇总')
print('=' * 78)
from collections import Counter
c = Counter(fn for fn, _, _, _ in danger)
for fn, n in c.most_common():
    print('  %-30s %d 处' % (fn, n))
print('  合计 %d 处需复核' % len(danger))