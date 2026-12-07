"""第5条 - 2：model3.json 逐字段对比（唯一两边都有的配置文件）。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', 'feiteliekaer_4', 'feiteliekaer_4.model3.json')
GAL = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4',
                   'feiteliekaer_4.model3.json')

s = json.load(io.open(SIR, encoding='utf-8'))
g = json.load(io.open(GAL, encoding='utf-8'))

print('=== 顶层键 ===')
print(f'  SIREN: {sorted(s.keys())}')
print(f'  画廊 : {sorted(g.keys())}')
print()

print('=== FileReferences ===')
sf = s.get('FileReferences') or {}
gf = g.get('FileReferences') or {}
for k in sorted(set(sf) | set(gf)):
    sv, gv = sf.get(k), gf.get(k)
    if k in ('Textures', 'Motions', 'Expressions'):
        sl = len(sv) if isinstance(sv, list) else (len(sv) if isinstance(sv, dict) else 0)
        gl = len(gv) if isinstance(gv, list) else (len(gv) if isinstance(gv, dict) else 0)
        mark = '✅' if sl == gl else '⚠️'
        print(f'  {mark} {k:14s} SIREN={sl:4d}  画廊={gl:4d}')
    else:
        mark = '✅' if sv == gv else '⚠️'
        print(f'  {mark} {k:14s} SIREN={sv!r}  画廊={gv!r}')
print()

print('=== Textures 路径前缀对比 ===')
st = sf.get('Textures') or []
gt = gf.get('Textures') or []
print(f'  SIREN[{len(st)}]: {st[:3]}')
print(f'  画廊 [{len(gt)}]: {gt[:3]}')
print()

print('=== HitAreas ===')
sh = s.get('HitAreas') or []
gh = g.get('HitAreas') or []
print(f'  SIREN[{len(sh)}] 前 5: {sh[:5]}')
print(f'  画廊 [{len(gh)}] 前 5: {gh[:5]}')
# 名字集合对比
sn = set((h.get('Name') if isinstance(h, dict) else h) for h in sh)
gn = set((h.get('Name') if isinstance(h, dict) else h) for h in gh)
print(f'  名字集合相同? {sn == gn}')
if sn != gn:
    print(f'    只在 SIREN: {sorted(sn - gn)[:10]}')
    print(f'    只在画廊 : {sorted(gn - sn)[:10]}')
# Id 字段
sid = set((h.get('Id') if isinstance(h, dict) else None) for h in sh) - {None}
gid = set((h.get('Id') if isinstance(h, dict) else None) for h in gh) - {None}
print(f'  Id 字段：SIREN {len(sid)} 个 / 画廊 {len(gid)} 个')
print()

print('=== Groups（画廊独有？）===')
print(f'  SIREN Groups: {s.get("Groups")}')
print(f'  画廊  Groups: {g.get("Groups")}')
