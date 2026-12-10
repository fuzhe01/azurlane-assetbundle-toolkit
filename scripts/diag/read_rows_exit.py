import io
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')
print('=== L14460..L14475 __l2Rows 实现 ===')
for i in range(14459, min(14476, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))