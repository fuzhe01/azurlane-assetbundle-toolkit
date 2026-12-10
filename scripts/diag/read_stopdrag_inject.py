import io
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_stopdrag.py'
lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
print('=== L100..L145（注入逻辑）===')
for i in range(99, min(146, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))