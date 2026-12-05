"""最终校验对账表完整性：67 个函数全部填状态，且每行都有真源行号。"""
import io
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'docs', 'MECHANISM_PARITY.md')
IDX = os.path.join(ROOT, '.diag', 'lua_func_index.json')

s = io.open(P, encoding='utf-8').read()
funcs = json.load(open(IDX, encoding='utf-8'))['funcs']
all_names = set(f['name'] for f in funcs)

rows = {}
for ln in s.split('\n'):
    if not ln.startswith('| `L'):
        continue
    cols = [c.strip() for c in ln.split('|')]
    if len(cols) < 7:
        continue
    name = cols[2].strip('`')
    st = cols[6].strip('`')
    loc = cols[1].strip('`')
    rows[name] = (loc, st)

print('== 对账表完整性校验 ==')
print('  真源函数总数: %d' % len(all_names))
print('  表中行数    : %d' % len(rows))
print()

missing = sorted(all_names - set(rows))
if missing:
    print('  ❌ 未填函数 %d 个:' % len(missing))
    for m in missing:
        print('     %s' % m)
else:
    print('  ✅ 67 个函数全部有行')

# 每行必须有行号
no_loc = [n for n, (loc, st) in rows.items() if not re.match(r'^L\d+-\d+$', loc)]
if no_loc:
    print('  ❌ 缺行号的行: %s' % no_loc[:5])
else:
    print('  ✅ 每行都有真源行号')

# 状态枚举合法性
VALID = {'✅', '⚠️', '❌', '❓', 'UNKNOWN', 'N/A'}
bad_st = [(n, st) for n, (loc, st) in rows.items() if st not in VALID]
if bad_st:
    print('  ❌ 非法状态: %s' % bad_st[:5])
else:
    print('  ✅ 状态枚举全部合法')

cnt = Counter(st for _, st in rows.values())
print()
print('  状态分布: %s' % dict(cnt))
print()
if not missing and not no_loc and not bad_st:
    print('  ✅ 对账表完整（%d/%d 个函数，全部有行号与合法状态）' % (len(rows), len(all_names)))
    sys.exit(0)
else:
    print('  ❌ 仍有缺口')
    sys.exit(1)
