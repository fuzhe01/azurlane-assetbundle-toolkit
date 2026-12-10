"""只读：看 L19460-19485 的 __l2ClickRule 出口在哪个 handler、绑在哪个元素。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

# 找 __l2ClickRule 定义行
ln = None
for i, l in enumerate(lines, 1):
    if '__l2ClickRule' in l and 'window.' in l:
        ln = i
        break
print('__l2ClickRule 定义在 L%d' % ln)

print()
print('=== L%d-12 .. L%d+8 ===' % (ln, ln))
for j in range(max(0, ln - 13), min(ln + 9, len(lines))):
    print('%5d| %s' % (j + 1, lines[j][:105]))

print()
print('=== 该 handler 绑在哪个元素（往前找 addEventListener）===')
for i in range(ln - 1, max(0, ln - 120), -1):
    if re.search(r'addEventListener|onpointer|\.onup|pointerup', lines[i]):
        print('  L%-6d %s' % (i + 1, lines[i].strip()[:100]))