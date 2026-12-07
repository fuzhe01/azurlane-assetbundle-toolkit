"""检查：只有静态立绘、没有 Spine/Live2D 的皮肤，是否进了索引。

用户疑问：单独只有静态立绘的皮肤的名字和索引是否解决了？
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))

# 盘上立绘 stem
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
paint = set()
for f in os.listdir(PV):
    if f.endswith('.png') and not re.search(r'_face\d+$', f[:-4]):
        paint.add(f[:-4])

idx_keys = set(sk['key'] for s in idx['ships'] for sk in (s.get('skins') or []) if sk.get('key'))
JUNK = {'22', '33', 'unknown3'}
paint -= JUNK

only_paint = paint - idx_keys
print(f'盘上主立绘: {len(paint)}')
print(f'索引皮肤  : {len(idx_keys)}')
print(f'只在盘上、未进索引: {len(only_paint)}')
print()

# 分类：这些未进索引的，有多少是「纯静态立绘」（无 spine 无 live2d）
l2d = set(d for d in os.listdir(os.path.join(ROOT, 'Output', 'Live2D'))
          if os.path.isdir(os.path.join(ROOT, 'Output', 'Live2D', d)))
sp = set(d for d in os.listdir(os.path.join(ROOT, 'Output', 'Spine_v2'))
         if os.path.isdir(os.path.join(ROOT, 'Output', 'Spine_v2', d)))

pure_static = sorted(only_paint - l2d - sp)
print(f'其中纯粹只有立绘（无 L2D 也无 Spine）: {len(pure_static)}')
print('  样例:', pure_static[:15])
print()

# 抽样看它们的名字能不能拿到
meta = json.load(io.open(os.path.join(ROOT, 'Output', 'ship_meta.json'), encoding='utf-8'))
def norm(s):
    return re.sub(r'_\d+$', '', re.sub(r'_(hx|n)$', '', s))

named = 0
samples = []
for k in pure_static[:40]:
    e = meta.get(k) or {}
    if not e:
        b = norm(k)
        for mk in meta:
            if norm(mk) == b:
                e = meta[mk]
                break
    sn = e.get('skin_name')
    if sn:
        named += 1
    if len(samples) < 12:
        samples.append((k, e.get('cn'), sn))
print(f'抽样 40 个里有 skin_name 的: {named}')
print(f'{"key":26s} {"舰名":14s} {"皮肤名"}')
for k, cn, sn in samples:
    print(f'  {k:26s} {str(cn or "-"):14s} {str(sn or "(无)")[:24]}')
