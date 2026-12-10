import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = r'D:\azurlane-assetbundle-toolkit\scripts\update_pipeline.py'
lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')

print('=== STEPS 里的所有步骤（按顺序）===')
n = 0
for i, l in enumerate(lines, 1):
    if re.search(r"\(\s*'[\w/]+\.py'", l):
        n += 1
        print('  %2d. L%-6d %s' % (n, i, l.strip()[:100]))
    if 'split_big_configs' in l and n > 0:
        print('  --- 到此为止（含 split）---')
        break