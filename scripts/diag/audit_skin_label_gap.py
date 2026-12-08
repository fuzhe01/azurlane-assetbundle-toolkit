"""查皮肤名未解析的根因：为什么有些皮肤有真名、有些是「皮肤N」。

## 已确认
腓特烈·卡尔：
  feiteliekaer    → 默认立绘    （应有的）
  feiteliekaer_2  → 皮肤2       ← 未解析
  feiteliekaer_3  → 夏日防晒计划  ✅
  feiteliekaer_4  → 午夜频道      ✅

## 判据
1. `inputs/azdata/ship_skin_template.json` 里有没有 feiteliekaer_2 这一行？
2. 若有，它的 skin_name 是什么？
3. 索引器的 `_meta_of_base` / `_SKIN_TPL_BY_PAINTING` 为什么没匹上？
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
TPL = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
SKIN_TABLE = os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_table.json')


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception as e:
        print(f'  读取失败 {os.path.basename(p)}: {e}')
        return {}


print('=== 1. ship_skin_template.json 里 feiteliekaer* 的行 ===')
tpl = load(TPL)
print(f'  总行数: {len(tpl)}')
hits = []
for k, v in tpl.items():
    if not isinstance(v, dict):
        continue
    pn = str(v.get('painting') or '') or str(v.get('painting_name') or '')
    if 'feiteliekaer' in pn.lower() or 'feiteliekaer' in str(k).lower():
        hits.append((k, v))
print(f'  命中 {len(hits)} 行')
for k, v in hits[:14]:
    print(f'    id={k}  painting={v.get("painting")!r}  '
          f'name={v.get("name")!r}  skin_name={v.get("skin_name")!r}')

print()
print('=== 2. 索引器的模板索引是怎么建的 ===')
src = io.open(os.path.join(ROOT, 'scripts', 'build_gallery_index.py'),
              encoding='utf-8').read()
m = re.search(r'_SKIN_TPL_BY_PAINTING\s*=\s*\{', src)
if m:
    i = m.end() - 1
    depth = 0
    while i < len(src):
        if src[i] == '{':
            depth += 1
        elif src[i] == '}':
            depth -= 1
            if depth == 0:
                break
        i += 1
    # 打印上下文
    start = max(0, m.start() - 300)
    print(src[start:m.end() + 40])
    print('  ...')
    print(src[i - 200:i + 1])

print()
print('=== 3. 全库皮肤「皮肤N」未解析的统计 ===')
import glob
p = sorted(glob.glob(os.path.join(ROOT, '.diag', 'idx_npcfix_*', 'index.json')))[-1]
d = json.load(io.open(p, encoding='utf-8'))
un = []
tot = 0
for s in d.get('ships') or []:
    for sk in (s.get('skins') or []):
        tot += 1
        lb = str(sk.get('label') or '')
        if re.match(r'^皮肤\d*$', lb) or lb.endswith('·无背景版') and re.match(r'^皮肤\d*', lb):
            un.append((s.get('name'), sk.get('key'), lb))
print(f'  皮肤总数 {tot}，未解析 {len(un)}（{len(un) / max(1, tot) * 100:.1f}%）')
print()
print('  按 base（去编号去 _n）分组，看是不是整组都缺：')
from collections import defaultdict
g = defaultdict(list)
for nm, k, lb in un:
    base = re.sub(r'_\d+(_n)?$', '', str(k))
    base = re.sub(r'_n$', '', base)
    g[base].append((k, lb))
full = [b for b, v in g.items() if len(v) >= 2]
print(f'    至少 2 个皮肤未解析的 base: {len(full)}')
for b in sorted(full)[:15]:
    print(f'      {b}: {[(k, l) for k, l in g[b]]}')