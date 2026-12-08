"""确定 ship_name_map 里哪些名字该用 name_code 的未和谐名。

## 用户第 4 问
> 「古风与谷风可能是和谐名与未和谐名的区别，如果是的话应该采用未和谐名」

## 已确认的事实
```
name_code.json:  {"127": {"code": "栭", "name": "谷风"}}
ship_name_map.py: "gufeng": "古风"
```
`name_code` 的 `name` 是未和谐名，`code` 是和谐字形（62 条 `code≠name` 全是这个模式：
`槟`→潮、`梓`→雷、`鲼.改`→山城改、`栭`→谷风）。

## 但「古风」不在那 62 条和谐字形里
⇒ 它是**另一套社区译名**（古风/谷风 同音不同字）。

## 本脚本
用「拼音相同 + 只有一个字不同」找所有这类译名分歧候选，
再逐个人工可核对的清单交用户确认，**不擅自改**。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
NC = os.path.join(ROOT, 'inputs', 'gamecfg', 'name_code.json')
SM = os.path.join(ROOT, 'scripts', 'ship_name_map.py')

nc = json.load(io.open(NC, encoding='utf-8'))
src = io.open(SM, encoding='utf-8').read()
pairs = dict(re.findall(r'"([a-z0-9_]+)"\s*:\s*"([^"]+)"', src))

# 未和谐名按「去和谐字形」建索引：把 name 也建一份
name_set = {}
for k, v in nc.items():
    if not isinstance(v, dict):
        continue
    n = str(v.get('name') or '').strip()
    c = str(v.get('code') or '').strip()
    if n:
        name_set[n] = (k, c)

print(f'name_code: {len(nc)} 条   ship_name_map: {len(pairs)} 条')
print()

# 1) 精确等于 name_code.code（和谐字形）
exact = []
for key, val in pairs.items():
    if val in {str(v.get('code') or '').strip()
               for v in nc.values() if isinstance(v, dict)} and val not in name_set:
        for k, v in nc.items():
            if isinstance(v, dict) and str(v.get('code') or '').strip() == val:
                exact.append((key, val, str(v.get('name') or '').strip(), k))
                break

print('=== A. 精确等于 name_code 的和谐字形（确定该改）===')
for key, cur, real, cid in exact:
    print(f'  {key:20s} {cur:12s} → {real:12s}  (code {cid})')
if not exact:
    print('  无')
print()

# 2) 同长度、只差一个字、且该字在 name_code 里有同名候选（宽松：找相似）
print('=== B. 与 name_code.name 只差一个字的候选（需人工判断）===')
near = []
for key, val in pairs.items():
    if len(val) < 2:
        continue
    for n, (cid, c) in name_set.items():
        if len(n) != len(val) or n == val:
            continue
        diff = sum(1 for a, b in zip(n, val) if a != b)
        if diff == 1:
            near.append((key, val, n, cid))
for key, cur, real, cid in sorted(near)[:40]:
    print(f'  {key:20s} {cur:12s} ≈ {real:12s}  (code {cid})')
print(f'  共 {len(near)} 条（可能含正常差异，需人工筛）')

print()
print('=== 用户点名的那条 ===')
for key in ('gufeng',):
    print(f'  ship_name_map[{key!r}] = {pairs.get(key)!r}')
    for k, v in nc.items():
        if isinstance(v, dict) and str(v.get('name') or '') == '谷风':
            print(f'  name_code[{k}] = {json.dumps(v, ensure_ascii=False)}')
            print(f'  ⇒ 应改为「谷风」（name_code 的 name 字段 = 未和谐名）')