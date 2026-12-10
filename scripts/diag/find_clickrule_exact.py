"""只读：精确定位 __l2ClickRule 赋值行与其 handler 的完整上下文。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

# 精确找赋值（window.__l2ClickRule = 或 ={，排除注释）
assigns = []
for i, l in enumerate(lines, 1):
    t = l.strip()
    if t.startswith(('*', '//', '/*')):
        continue
    if re.search(r'window\.__l2ClickRule\s*=', l):
        assigns.append((i, l.strip()[:100]))

print('真实赋值处:', assigns)

for ln, _ in assigns:
    print()
    print('=== L%d 上下文 ===' % ln)
    for j in range(max(0, ln - 25), min(ln + 12, len(lines))):
        t = lines[j]
        mark = ''
        if re.search(r'addEventListener|onpointer', t):
            mark = '  ←绑定'
        if re.search(r'window\.__l2ClickRule', t):
            mark = '  ←赋值'
        if re.search(r'const isClick|let isClick', t):
            mark = '  ←判定'
        print('%5d| %s%s' % (j + 1, t[:100], mark))