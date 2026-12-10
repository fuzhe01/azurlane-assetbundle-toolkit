import io
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_stopdrag.py',
                encoding='utf-8', errors='replace').read().split('\n')
print('=== L85..L106（页面就绪逻辑）===')
for i in range(84, min(107, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))