"""验证第三版口径：纯静态立绘皮肤是否都进索引了。"""
import glob
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
p = sorted(glob.glob(ROOT + r'\.diag\idx_v4_*\index.json'))[-1]
d = json.load(io.open(p, encoding='utf-8'))
print('产物:', os.path.basename(os.path.dirname(p)))
print('counts:', json.dumps(d.get('counts'), ensure_ascii=False))
print()

PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
paint = set()
for f in os.listdir(PV):
    if f.endswith('.png') and not re.search(r'_face\d+$', f[:-4]):
        paint.add(f[:-4])
JUNK = {'22', '33', 'unknown3'}
paint -= JUNK

idx_keys = set(sk['key'] for s in d['ships'] for sk in (s.get('skins') or []) if sk.get('key'))
sil = set(x.get('key') for x in (d.get('silhouettes') or []))
var = set(x.get('key') for x in (d.get('variants') or []))

print(f'盘上主立绘(去JUNK): {len(paint)}')
print(f'索引 skins        : {len(idx_keys)}')
print(f'剪影 silhouettes   : {len(sil)}')
print(f'变体 variants      : {len(var)}')
print()

missing = paint - idx_keys - sil - var
print(f'仍未覆盖: {len(missing)}')
if missing:
    print('  样例:', sorted(missing)[:15])
print()

# 关键：那 3623 个纯静态立绘现在覆盖了吗
l2d = set(x for x in os.listdir(os.path.join(ROOT, 'Output', 'Live2D'))
          if os.path.isdir(os.path.join(ROOT, 'Output', 'Live2D', x)))
sp = set(x for x in os.listdir(os.path.join(ROOT, 'Output', 'Spine_v2'))
         if os.path.isdir(os.path.join(ROOT, 'Output', 'Spine_v2', x)))
pure = paint - l2d - sp
cov = pure & idx_keys
print(f'纯静态立绘（无 L2D 无 Spine）: {len(pure)}')
print(f'  已进索引: {len(cov)}  ({len(cov)/max(1,len(pure))*100:.1f}%)')
print(f'  未进索引: {len(pure - idx_keys - sil - var)}')
print()

# 名字解析覆盖率
named = sum(1 for s in d['ships'] for sk in (s.get('skins') or [])
            if sk.get('label') and not str(sk['label']).startswith('皮肤')
            and sk['label'] != '默认立绘')
total = sum(len(s.get('skins') or []) for s in d['ships'])
print(f'皮肤名解析: 真名 {named} / 总 {total} ({named/max(1,total)*100:.1f}%)')
ship_named = sum(1 for s in d['ships'] if s.get('hasCn'))
print(f'舰名解析: {ship_named} / {len(d["ships"])}')
