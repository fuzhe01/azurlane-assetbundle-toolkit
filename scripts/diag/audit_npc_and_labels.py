"""核查三类问题：
1. npc* 角色是否是本体角色的子集（重复）
2. 皮肤名未解析的分布（显示成"皮肤N"的）
3. 静态立绘索引与命名
"""
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
ships = idx.get('ships') or []
print(f'ships: {len(ships)}  counts: {json.dumps(idx.get("counts"), ensure_ascii=False)}')
print()

# ---------- 1. npc* 角色 ----------
print('=' * 78)
print('1. 索引里 category/name 含 npc 的角色')
print('=' * 78)
npcs = []
for s in ships:
    nm = str(s.get('name') or '')
    ky = str(s.get('key') or '')
    if 'npc' in nm.lower() or 'npc' in ky.lower() or s.get('npc'):
        npcs.append(s)
for s in npcs:
    skins = s.get('skins') or []
    print(f"  key={s.get('key'):24s} name={str(s.get('name')):16s} "
          f"cat={s.get('category'):8s} skins={len(skins)}")
    for sk in skins[:8]:
        print(f"      - {sk.get('key')}  label={sk.get('label')!r}  image={bool(sk.get('image'))}")
print()

# 找 feiteliekaer 系列
print('--- 含 feiteliekaer 的所有角色 ---')
for s in ships:
    if 'feiteliekaer' in str(s.get('key', '')).lower():
        skins = s.get('skins') or []
        print(f"  key={s.get('key'):22s} name={str(s.get('name')):14s} "
              f"cat={s.get('category'):8s} skins={len(skins)} spine={s.get('spineSkins')} l2d={s.get('live2dSkins')}")
        for sk in skins:
            print(f"      - {sk.get('key'):24s} label={sk.get('label')!r}")

print()
print('=' * 78)
print('2. 皮肤名未解析（label 形如「皮肤N」或与 key 相同）')
print('=' * 78)
unresolved = []
for s in ships:
    for sk in (s.get('skins') or []):
        lb = str(sk.get('label') or '')
        if re.match(r'^皮肤\d*$', lb) or not lb:
            unresolved.append((s.get('key'), s.get('name'), sk.get('key'), lb))
print(f'未解析皮肤名: {len(unresolved)} / '
      f'{sum(len(s.get("skins") or []) for s in ships)}')
by_prefix = defaultdict(int)
for _, _, k, _ in unresolved:
    by_prefix[k.split('_')[0] if k else '?'] += 1
print(f'  按前缀分布（前 10）: {dict(sorted(by_prefix.items(), key=lambda x: -x[1])[:10])}')
print('  样例（前 20）:')
for a, b, c, d in unresolved[:20]:
    print(f'    ship={a:18s} skin={c:26s} label={d!r}')

print()
print('=' * 78)
print('3. 纯静态立绘皮肤（无 spine 无 live2d）的名字解析率')
print('=' * 78)
pure = []
for s in ships:
    for sk in (s.get('skins') or []):
        if not sk.get('spine') and not sk.get('live2d') and sk.get('image'):
            pure.append((s.get('key'), s.get('name'), sk.get('key'), sk.get('label')))
print(f'纯静态立绘皮肤: {len(pure)}')
n_ok = sum(1 for _, _, _, lb in pure if lb and not re.match(r'^皮肤\d*$', str(lb)))
print(f'  有名: {n_ok}  无名: {len(pure) - n_ok}  ({n_ok / max(1, len(pure)) * 100:.1f}%)')
print('  无名样例（前 15）:')
cnt = 0
for a, b, c, d in pure:
    if d and not re.match(r'^皮肤\d*$', str(d)):
        continue
    print(f'    ship={str(b):14s} skin={str(c):26s} label={d!r}')
    cnt += 1
    if cnt >= 15:
        break