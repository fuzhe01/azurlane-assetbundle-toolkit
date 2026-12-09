"""真·交叉校验：用社区 lua 快照核对我们的 ship_l2d.json 字段。

## 与 2026-12-09 那次的关键区别
```
上次：社区快照 md5 = 9CCF58EC = 我们的真源 ⇒ 同一个文件 ⇒ A vs A，无效
本次：社区快照 md5 = a2e3c6cc ≠ 我们的 9CCF58EC ⇒ 真·两个版本
     且社区 4033 个 lid vs 我们 3900（多 133 个）
```

## 判据
```
① lid 覆盖：我们的 3900 行是否都在社区里
② 字段一致：parameter / draw_able_name 两字段逐行比对
   SAME            一致
   FIELD_DIFF      不一致（重点：可能是我们解密错，或社区滞后）
   NO_COMM_ROW     社区里没有这行
```
"""
import hashlib
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
OURS = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
COMM = os.path.join(ROOT, '.diag', 'lua_snapshot', 'CN', 'sharecfg', 'ship_l2d.lua')

FIELDS = ['parameter', 'draw_able_name']

d = json.load(io.open(OURS, encoding='utf-8'))
txt = io.open(COMM, encoding='utf-8', errors='replace').read()
print('azdata: %d 行' % len(d))
print('社区 lua: %d 字符' % len(txt))

# ① 解析社区的 lid 列表
m = re.search(r'pg\.ship_l2d\.all\s*=\s*\{(.*?)\}', txt, re.S)
comm_keys = set(re.findall(r'\b(\d{3,})\b', m.group(1))) if m else set()
our_keys = set(str(k) for k in d.keys())
print()
print('=== ① lid 覆盖 ===')
print('  我们: %d  社区: %d' % (len(our_keys), len(comm_keys)))
print('  只在我们: %d %s' % (len(our_keys - comm_keys),
                            sorted(our_keys - comm_keys)[:5]))
print('  只在社区: %d %s' % (len(comm_keys - our_keys),
                            sorted(comm_keys - our_keys)[:5]))

# ② 定位社区的每行块，抽两字段
# lua 形态（从 crosscheck 脚本注释看）：
#   [1031651] = {
#       id = 1031651,
#       parameter = "...",
#       draw_able_name = "...",
#   },
print()
print('=== ② 字段比对 ===')
SAME = DIFF = NO_ROW = 0
diffs = []

for lid in sorted(our_keys, key=lambda x: int(x) if x.isdigit() else 0):
    # 在社区文本里找 [lid] = { ... }
    pat = re.compile(r'\[\s*' + re.escape(lid) + r'\s*\]\s*=\s*\{(.*?)\n\s*\}', re.S)
    mm = pat.search(txt)
    if not mm:
        NO_ROW += 1
        continue
    block = mm.group(1)
    row = d[lid]
    bad = []
    for f in FIELDS:
        vm = re.search(r'\b' + f + r'\s*=\s*"([^"]*)"', block)
        if not vm:
            vm = re.search(r"\b" + f + r"\s*=\s*'([^']*)'", block)
        cv = vm.group(1) if vm else None
        ov = row.get(f)
        if isinstance(ov, list):
            ov = ','.join(str(x) for x in ov)
        if cv is None:
            continue
        if str(ov) == cv:
            continue
        bad.append({'lid': lid, 'field': f, 'comm': cv[:80], 'ours': str(ov)[:80]})
    if bad:
        DIFF += 1
        diffs.extend(bad)
    else:
        SAME += 1

print('  SAME      : %d' % SAME)
print('  FIELD_DIFF: %d' % DIFF)
print('  NO_COMM_ROW: %d' % NO_ROW)
print()
if diffs:
    print('  差异样例（最多 12 条）:')
    for x in diffs[:12]:
        print('    lid=%-10s %-16s 社区=%r' % (x['lid'], x['field'], x['comm']))
        print('    %-30s 我们=%r' % ('', x['ours']))
else:
    print('  ✅ 两字段全一致')

# ③ 写结果
out = os.path.join(ROOT, '.diag', 'crosscheck_real.json')
res = {
    'community_md5': hashlib.md5(io.open(COMM, 'rb').read()).hexdigest(),
    'community_bytes': os.path.getsize(COMM),
    'community_lids': len(comm_keys),
    'ours_rows': len(our_keys),
    'only_ours': sorted(our_keys - comm_keys),
    'only_community': sorted(comm_keys - our_keys)[:200],
    'same': SAME, 'field_diff': DIFF, 'no_comm_row': NO_ROW,
    'diffs': diffs[:300],
}
io.open(out, 'w', encoding='utf-8').write(
    json.dumps(res, ensure_ascii=False, indent=1))
print()
print('结果已写 %s' % out)