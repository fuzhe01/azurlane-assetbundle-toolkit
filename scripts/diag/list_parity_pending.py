"""列出对账表里尚未填写的行（供本轮继续填）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

core, tail = [], []
in_tail = False
for ln in s.split('\n'):
    if ln.startswith('## 其余真源函数'):
        in_tail = True
        continue
    if not ln.startswith('| `L'):
        continue
    cols = [c.strip() for c in ln.split('|')]
    # cols[0]=''  cols[1]=`Lxxx-yy`  cols[2]=`name` ...
    name = cols[2].strip('`') if len(cols) > 2 else '?'
    loc = cols[1].strip('`') if len(cols) > 1 else '?'
    if in_tail:
        tail.append((loc, name))
    elif '`❓`' in ln:
        core.append((loc, name))

print('=== 核心表里仍为 ❓ 的（%d 个）===' % len(core))
for loc, name in core:
    print('  %-14s %s' % (loc, name))
print()
print('=== 末尾「其余真源函数」清单（%d 个，全部待查）===' % len(tail))
for loc, name in tail:
    print('  %-14s %s' % (loc, name))
print()
print('合计待填: %d' % (len(core) + len(tail)))
