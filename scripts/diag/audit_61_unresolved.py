"""列出剩余 61 个未解析皮肤名，逐个查它们在模板/其它数据源里的真实情况。"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
tpl = json.load(io.open(os.path.join(ROOT, 'inputs', 'azdata',
                                     'ship_skin_template.json'), encoding='utf-8'))
meta = json.load(io.open(os.path.join(ROOT, 'Output', 'ship_meta.json'),
                         encoding='utf-8'))

# 模板 painting -> name
tpl_by_paint = {}
for k, v in tpl.items():
    if isinstance(v, dict) and v.get('painting'):
        tpl_by_paint.setdefault(str(v['painting']), v)

PLACE = re.compile(r'^皮肤\d*')
print(f'模板 painting: {len(tpl_by_paint)}')
print()

rows = []
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        lb = str(sk.get('label') or '')
        if PLACE.match(lb) or not lb:
            rows.append((s.get('name'), sk.get('key'), lb))

print(f'=== 未解析 {len(rows)} 个 ===')
print(f'{"舰名":14s} {"skin key":28s} {"当前 label":14s} 模板里有?')
print('-' * 92)
for nm, k, lb in rows:
    kk = str(k)
    # 试几种归一
    cands = [kk, re.sub(r'_n$', '', kk), re.sub(r'_\d+(_n)?$', '', kk)]
    found = None
    for c in cands:
        if c in tpl_by_paint:
            found = tpl_by_paint[c]
            break
    info = ''
    if found:
        info = f"name={found.get('name')!r} id={found.get('id')}"
    else:
        # 在 ship_meta 里找
        m = meta.get(kk) or {}
        if m:
            info = f"[meta] skin_name={m.get('skin_name')!r} cn={m.get('cn')!r}"
        else:
            info = '两处都没有'
    print(f'{str(nm):14s} {kk:28s} {lb:14s} {info}')