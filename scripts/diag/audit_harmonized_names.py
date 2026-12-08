"""统计「ship_name_map 的和谐名 vs name_code 的未和谐名」全部差异。

## 用户第 4 问的延伸
> 「古风与谷风可能是和谐名与未和谐名的区别，如果是的话应该采用未和谐名」

已确认：`name_code.json` 的 `name` 是未和谐名，`code` 是和谐字形。
⇒ 全库核对 `ship_name_map.py` 有多少条用的是和谐名。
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
IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')

nc = json.load(io.open(NC, encoding='utf-8'))
# 未和谐名集合 / 和谐字形集合
good = {}     # name -> code_id
bad = {}      # code(字形) -> (code_id, name)
for k, v in nc.items():
    if not isinstance(v, dict):
        continue
    code = str(v.get('code') or '').strip()
    name = str(v.get('name') or '').strip()
    if name:
        good.setdefault(name, k)
    if code and code != name:
        bad.setdefault(code, (k, name))

print(f'name_code: {len(nc)} 条')
print(f'  未和谐名（name）: {len(good)} 个')
print(f'  和谐字形（code≠name）: {len(bad)} 个')
print()

# 解析 ship_name_map.py
src = io.open(SM, encoding='utf-8').read()
pairs = re.findall(r'"([a-z0-9_]+)"\s*:\s*"([^"]+)"', src)
print(f'ship_name_map.py: {len(pairs)} 条')

# 逐条判断：映射值是否等于某个和谐字形
hits = []
for key, val in pairs:
    if val in bad:
        cid, real = bad[val]
        hits.append((key, val, real, cid))
print(f'  用了和谐字形的: {len(hits)}')
print()
print(f'{"ship key":22s} {"当前(和谐名)":14s} {"应为(未和谐)":14s} code')
print('-' * 74)
for key, val, real, cid in sorted(hits, key=lambda x: x[0]):
    print(f'{key:22s} {val:14s} {real:14s} {cid}')

print()
print('=== 这些船在索引里现在显示什么 ===')
idx = json.load(io.open(IDX, encoding='utf-8'))
by_name = {}
for s in idx.get('ships') or []:
    by_name.setdefault(str(s.get('name') or ''), []).append(s.get('id') or s.get('name'))
n_aff = 0
for key, val, real, cid in hits:
    got = by_name.get(val)
    if got:
        n_aff += 1
        print(f'  {key:22s} 索引里显示 {val!r}（{len(got)} 张卡）→ 应为 {real!r}')
print()
print(f'受影响角色: {n_aff} / {len(hits)}')

out = os.path.join(ROOT, '.diag', 'name_harmonized.json')
io.open(out, 'w', encoding='utf-8', newline='\n').write(
    json.dumps([{'key': k, 'cur': v, 'real': r, 'code': c} for k, v, r, c in hits],
               ensure_ascii=False, indent=1))
print(f'[WRITE] {out}')