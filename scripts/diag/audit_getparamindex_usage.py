"""全库排查 getParameterIndex 的错误用法。

## 真相（实测定性）
```
core.getParameterIndex('不存在的名字') → 返回 count + n（越界，不是 -1）
core.getParameterValueByIndex(越界)    → 返回 0（不抛）
core.setParameterValueByIndex(越界)    → no-throw，写后能读回（假成功）
```

## 正确判据
```js
var i = core.getParameterIndex(name);
var exists = (i >= 0 && i < core.getParameterCount());
```

## 本脚本找出所有需要修的点
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

TARGETS = [
    'gallery_src/index.html',
    'gallery_src/l2d_ambient.js',
    'gallery_src/l2d_selftest.js',
    'gallery_src/l2d_hud_data.js',
    'gallery_src/l2d_clickresp.js',
    'gallery_src/l2d_hittest.js',
    'gallery_src/l2d_motion.js',
    'gallery_src/l2d_relation.js',
    'gallery_src/l2d_look.js',
    'gallery_src/l2d_uictrl.js',
    'gallery_src/l2d_fx.js',
    'gallery_src/l2d_colorpatch.js',
    'gallery_src/l2d_split.js',
    'gallery_src/l2d_target.js',
    'gallery_src/l2d_typejudge.js',
    'gallery_src/l2d_game_constants.js',
    'gallery_src/l2d_drag_types.js',
]

# 匹配 getParameterIndex(...) 后面跟着的关系判断
PAT = re.compile(
    r'getParameterIndex\s*\([^)]*\)\s*(>=|>|<|<=|===|!==|==)\s*(-?\d+)')
# 也匹配先存变量再判
PAT_VAR = re.compile(r'(?:var|let|const)\s+(\w+)\s*=\s*[^;]*getParameterIndex\s*\(')

total = 0
suspect = []
for rel in TARGETS:
    p = os.path.join(ROOT, rel.replace('/', '\\'))
    if not os.path.isfile(p):
        continue
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    for i, l in enumerate(lines, 1):
        t = l.strip()
        if t.startswith(('*', '//', '/*')):
            continue
        for m in PAT.finditer(l):
            total += 1
            op, val = m.group(1), m.group(2)
            # 只有「>= 0」或「> -1」是错的；「< 0」是反向判，也要看上下文
            is_err = (op == '>=' and val == '0') or (op == '>' and val == '-1')
            if is_err:
                suspect.append((rel, i, t[:110], 'WRONG(>=0)'))
            else:
                suspect.append((rel, i, t[:110], 'check(%s %s)' % (op, val)))

print('=== 所有 getParameterIndex 后跟关系判断的点 ===')
print('  总计 %d 处，其中 **>= 0 / > -1 型（错）** %d 处'
      % (total, sum(1 for x in suspect if x[3] == 'WRONG(>=0)')))
print()

cur_file = None
for rel, line, txt, kind in suspect:
    if rel != cur_file:
        print()
        print('--- %s ---' % rel)
        cur_file = rel
    mark = '🔴' if kind == 'WRONG(>=0)' else '  '
    print('  %s L%-6d %s' % (mark, line, txt))

print()
print('=' * 74)
print('需要修的位置清单（>= 0 型）')
print('=' * 74)
wrong = [(r, l) for r, l, t, k in suspect if k == 'WRONG(>=0)']
from collections import Counter
c = Counter(r for r, l in wrong)
for r, n in c.most_common():
    print('  %-30s %d 处' % (r, n))
print('  合计 %d 处' % len(wrong))
print()
print('修法：')
print('  var i = core.getParameterIndex(name);')
print('  var exists = (i >= 0 && i < core.getParameterCount());')