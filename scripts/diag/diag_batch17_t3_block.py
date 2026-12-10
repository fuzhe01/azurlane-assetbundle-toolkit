"""只读：精确定位 __l2Type3HoldTest 所在 try 块的起点与内部早期 return/throw。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
lines = io.open(P, encoding='utf-8').read().split('\n')

ln = 12580  # __l2Type3HoldTest

# 用 token-aware 的方式向前找最近的 try{ 起点（配对括号）
# 简化：直接看 L12530-12580 之间的控制流
print('=== L12535..L12590（Type3HoldTest 所在块全貌）===')
for i in range(12534, min(12591, len(lines))):
    t = lines[i]
    mark = ''
    if re.search(r'\btry\s*\{', t):
        mark = '  ← TRY'
    elif re.search(r'\breturn\b', t):
        mark = '  ← RETURN'
    elif re.search(r'\bthrow\b', t):
        mark = '  ← THROW'
    print('%5d| %s%s' % (i + 1, t[:96], mark))