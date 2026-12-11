import io
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_stopdrag.py',
                encoding='utf-8', errors='replace').read().split('\n')
print('=== L40..L85（浏览器启动 + URL）===')
for i in range(39, min(86, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))