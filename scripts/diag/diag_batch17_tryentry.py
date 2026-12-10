"""只读：定位 L12388 大 try 的起点与入口条件。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

# 从 L12427 (ClickCdState) 往前找最近的 try{，看它前面有什么条件
print('=== L12380..L12435（ClickCdState 所在大 try 的入口）===')
for i in range(12379, min(12436, len(lines))):
    t = lines[i]
    mark = '  ← TRY' if re.search(r'\btry\s*\{', t) else ''
    if re.search(r'\bif\s*\(', t):
        mark += '  ← IF'
    print('%5d| %s%s' % (i + 1, t[:96], mark))