"""重算并写回 MECHANISM_PARITY.md 的统计块。"""
import io
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

cnt = Counter()
rows = 0
for ln in s.split('\n'):
    if ln.startswith('| `L'):
        rows += 1
        m = re.search(r'\| `(✅|⚠️|❓|N/A|UNKNOWN|❌)` \|', ln)
        if m:
            cnt[m.group(1)] += 1
        elif '❓ 待查' in ln:
            cnt['❓'] += 1
        else:
            cnt['?'] += 1

print('行数 %d  分布 %s' % (rows, dict(cnt)))

# 重写统计块
OLD_STAT = re.search(
    r'## 统计\n\n\| 指标 \| 数值 \|\n\|---\|---\|\n(?:\|.*\|\n)+', s)
if not OLD_STAT:
    print('找不到统计块')
    sys.exit(1)

NEW = '## 统计\n\n'
NEW += '| 指标 | 数值 |\n|---|---|\n'
NEW += '| 真源函数总数 | 67 |\n'
NEW += '| 本表已填 | %d |\n' % rows
NEW += '| 未填（待查） | %d |\n' % (67 - rows)
for st in ('✅', '⚠️', '❓', 'N/A', 'UNKNOWN', '❌'):
    if cnt.get(st):
        NEW += '| 状态 `%s` | %d |\n' % (st, cnt[st])
NEW += '\n'

s = s[:OLD_STAT.start()] + NEW + s[OLD_STAT.end():]
io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
print('统计块已更新')
