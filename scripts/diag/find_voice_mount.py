import io
import re
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')
print('=== 所有 mountSkinVoice 调用上下文 ===')
for i, l in enumerate(lines, 1):
    if 'mountSkinVoice(' in l and 'function' not in l:
        print('  L%d: %s' % (i, l.strip()[:110]))
        for j in range(max(0, i - 3), min(i + 3, len(lines))):
            print('      %4d| %s' % (j + 1, lines[j].strip()[:90]))
print()
print('=== live2d 分支（L1570-1590）===')
for i in range(1569, min(1592, len(lines))):
    print('  %4d| %s' % (i + 1, lines[i][:100]))