"""核查 npc* 角色是否是本体角色的子集。

## 判据
npcXXX 的 skin key 若等于某个本体角色的 skin key（或 XXX 部分等于本体 key），
就说明它是重复卡片。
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
ships = idx.get('ships') or []

# 所有非 npc 角色的 skin key
normal_keys = set()
for s in ships:
    nm = str(s.get('name') or '')
    if nm.lower().startswith('npc'):
        continue
    for sk in (s.get('skins') or []):
        k = sk.get('key')
        if k:
            normal_keys.add(str(k))

print(f'非 npc 角色的 skin key: {len(normal_keys)}')
print()

npcs = [s for s in ships if str(s.get('name') or '').lower().startswith('npc')]
print(f'npc 角色: {len(npcs)}')
print()
print(f'{"npc name":34s} {"skin key":30s} 与本体关系')
print('-' * 96)

dup, uniq = [], []
for s in npcs:
    nm = str(s.get('name') or '')
    body = nm[3:]                       # 去掉 npc 前缀
    for sk in (s.get('skins') or []):
        k = str(sk.get('key'))
        if k in normal_keys:
            rel = '★ 完全重复（本体有同名 skin）'
            dup.append((nm, k))
        elif k.lower().startswith(body.lower()):
            rel = f'前缀宿主（{body}）'
            uniq.append((nm, k, 'prefix'))
        else:
            rel = f'独立（前缀不是 {body}）'
            uniq.append((nm, k, 'other'))
        print(f'{nm:34s} {k:30s} {rel}')

print()
print(f'★ 完全重复: {len(dup)}')
print(f'其他: {len(uniq)}')

print()
print('=== npc 角色的 skin 是否也出现在本体角色里（按 image 路径比）===')
img_of = {}
for s in ships:
    nm = str(s.get('name') or '')
    if nm.lower().startswith('npc'):
        continue
    for sk in (s.get('skins') or []):
        im = sk.get('image')
        if im:
            img_of.setdefault(im, []).append((nm, sk.get('key')))

hit = 0
for s in npcs:
    for sk in (s.get('skins') or []):
        im = sk.get('image')
        if im and im in img_of:
            hit += 1
            if hit <= 12:
                print(f"  npc {s.get('name'):30s} skin={str(sk.get('key')):24s} "
                      f"image={im}  ← 本体 {img_of[im][0]}")
print(f'  image 重复的 npc skin: {hit}')