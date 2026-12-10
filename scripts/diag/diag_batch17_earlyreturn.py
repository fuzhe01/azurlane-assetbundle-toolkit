"""只读：找 renderLive2D 里 L12000-12426 之间的提前 return。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

print('=== L12000..L12430 之间的 return（活代码）===')
for i in range(11999, min(12431, len(lines))):
    t = lines[i].strip()
    if t.startswith(('*', '//', '/*')):
        continue
    if re.search(r'\breturn\b', lines[i]):
        print('  L%-6d %s' % (i + 1, lines[i].strip()[:100]))

print()
print('=== 已知在 L12426 之前/之后的出口，用于二分 ===')
for i, l in enumerate(lines, 1):
    if re.search(r'window\.__l2\w+\s*=', l) and 11800 <= i <= 12650:
        name = re.search(r'window\.(__l2\w+)', l).group(1)
        print('  L%-6d %s' % (i, name))