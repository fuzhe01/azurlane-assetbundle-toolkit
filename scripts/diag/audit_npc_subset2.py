"""正确判断 npc* 角色是否是本体角色的子集。

## 用户指出的实例
> 「画廊中 npcfeiteliekaer 是只有一个静态立绘皮肤的角色，实际上是腓特烈·卡尔的子集，应该去除」

## 正确判据
npc 角色的 skin key 形如 `npcfeiteliekaer_3`，
去掉 `npc` 前缀得 `feiteliekaer_3`，若本体角色有同名 skin ⇒ 是重复。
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

# 本体角色（非 npc）的全部 skin key + image
body_skins = {}          # skin key -> (ship name, image)
body_imgs = {}           # image path -> (ship name, skin key)
for s in ships:
    nm = str(s.get('name') or '')
    if nm.lower().startswith('npc'):
        continue
    for sk in (s.get('skins') or []):
        k = str(sk.get('key') or '')
        if k:
            body_skins[k] = (nm, sk.get('image'))
        im = sk.get('image')
        if im:
            body_imgs.setdefault(im, []).append((nm, k))

npcs = [s for s in ships if str(s.get('name') or '').lower().startswith('npc')]
print(f'npc 角色 {len(npcs)} / 本体 skin key {len(body_skins)}')
print()

dup_key, dup_img, uniq = [], [], []
print(f'{"npc name":30s} {"skin key":30s} 判定')
print('-' * 96)
for s in npcs:
    nm = str(s.get('name') or '')
    for sk in (s.get('skins') or []):
        k = str(sk.get('key') or '')
        stripped = re.sub(r'^npc', '', k, flags=re.I)
        how = None
        if k in body_skins:
            how = f'★ key 完全重复（本体 {body_skins[k][0]}）'
            dup_key.append((nm, k, body_skins[k][0]))
        elif stripped in body_skins:
            how = f'★ 去 npc 前缀后重复（本体 {body_skins[stripped][0]} 有 {stripped}）'
            dup_key.append((nm, k, body_skins[stripped][0]))
        else:
            im = sk.get('image')
            if im and im in body_imgs:
                b = body_imgs[im][0]
                how = f'★ image 重复（本体 {b[0]} 的 {b[1]}）'
                dup_img.append((nm, k, b[0], b[1]))
            else:
                how = '独立（本体无对应）'
                uniq.append((nm, k))
        print(f'{nm:30s} {k:30s} {how}')

print()
print(f'★ key/前缀重复: {len(dup_key)}')
print(f'★ image 重复:   {len(dup_img)}')
print(f'  独立:         {len(uniq)}')

print()
print('=== 用户点名的实例 ===')
for nm, k in [(n, k) for n, k in
              [(str(s.get('name')), str(x.get('key')))
               for s in npcs for x in (s.get('skins') or [])]
              if 'feiteliekaer' in k.lower()]:
    print(f'  {nm} / {k}')
    stripped = re.sub(r'^npc', '', k, flags=re.I)
    print(f'    去前缀 → {stripped}，本体有? {stripped in body_skins}')
    if stripped in body_skins:
        print(f'    本体角色: {body_skins[stripped][0]}  image={body_skins[stripped][1]}')