"""只读：从 fireTrigger 调用点往上追 onUp 的点击成立条件。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

# L19907 是 fireTrigger 调用；onUp 函数起点在哪
print('=== 找 onUp 函数起点 ===')
for i in range(19906, 19000, -1):
    if re.search(r'(function onUp|const onUp|onUp\s*=|addEventListener\(.pointerup)', lines[i]):
        print('  L%d: %s' % (i + 1, lines[i][:100]))

print()
print('=== L19700..L19910 里所有位移/时间判定 ===')
for i in range(19699, min(19908, len(lines))):
    l = lines[i]
    t = l.strip()
    if t.startswith(('*', '//', '/*')):
        continue
    if re.search(r'moved|heldMs|6\b|30\b|0\.5|clickTrigger|CLICK|isClick|isDrag', l):
        print('  L%-6d %s' % (i + 1, t[:104]))