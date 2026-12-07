#!/usr/bin/env python3
"""精确回填 index.json 的皮肤真名 / 舰船属性 / 皮肤介绍（A 类接线）。

## 为什么必须「精确回填」而不是重跑索引器
`backfill_gallery_images.py` 头注释明确写过：
> 直接重跑 `build_gallery_index.py` 会把它变成 2412 船 / 18236 皮肤（重大回退）

⇒ `index.json` 是**发布精选子集**（169 船 / 238 皮肤）。
   要补字段只能就地改，不能重生成。

## 三类数据源（全部实测存在）
```
Output/ship_meta.json                    264 条，含 cn/faction/type/rarity/
                                          skin_name/voice_actor_name
inputs/azdata/ship_skin_template.json    2887 行，含 desc/shop_id/illustrator/tag
Output/WikiData/ship_data.json           895 条（wiki 兜底）
```

## 回填内容
1. `skins[].label`   ← ship_meta[key].skin_name     （现状 236/238 还是「皮肤N」）
2. `ships[].name`    ← ship_meta[base].cn           （现状有 78 条与真名不一致）
3. `ships[].faction/type/rarity`  ← 同上             （现状 60.4% 填充）
4. `skins[].desc/shopId/illustrator/voiceActor`     （当前全缺）
5. `ships[].voiceActor` / `nationalityCode` / `rarityCode` / `typeCode`

## 用法
  py -3 scripts/backfill_gallery_meta.py --dry-run
  py -3 scripts/backfill_gallery_meta.py
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GV = os.path.join(ROOT, 'Output', 'gallery_v2')
IDX = os.path.join(GV, 'index.json')
META = os.path.join(ROOT, 'Output', 'ship_meta.json')
SKIN_TPL = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def main():
    dry = '--dry-run' in sys.argv
    idx = load(IDX)
    meta = load(META)
    tpl = load(SKIN_TPL)

    # 皮肤模板：painting -> 行
    by_painting = {}
    for k, v in (tpl.items() if isinstance(tpl, dict) else []):
        if not isinstance(v, dict):
            continue
        p = v.get('painting')
        if p:
            by_painting[str(p)] = v

    ships = idx.get('ships') or []
    stat = {
        'label': 0, 'name': 0, 'faction': 0, 'type': 0, 'rarity': 0,
        'desc': 0, 'shopId': 0, 'illustrator': 0, 'va': 0,
    }
    total_skins = 0

    for ship in ships:
        base = ship.get('id')
        # ---- 舰船级 ----
        m = meta.get(base) or {}
        # 无 base 直命中时，用第一个 skin 的 base_painting 反查
        if not m:
            for sk0 in (ship.get('skins') or []):
                mm = meta.get(sk0.get('key'))
                if mm:
                    m = mm
                    break
        if m:
            if m.get('cn') and ship.get('name') != m['cn']:
                ship['name'] = m['cn']
                stat['name'] += 1
            for f in ('faction', 'type', 'rarity'):
                if m.get(f) and ship.get(f) != m[f]:
                    ship[f] = m[f]
                    stat[f] += 1
            if m.get('voice_actor_name') and ship.get('voiceActor') != m['voice_actor_name']:
                ship['voiceActor'] = m['voice_actor_name']
                stat['va'] += 1
            for f in ('nationality_code', 'rarity_code', 'type_code'):
                if m.get(f) is not None and ship.get(f) != m[f]:
                    ship[f] = m[f]

        # ---- 皮肤级 ----
        for sk in (ship.get('skins') or []):
            total_skins += 1
            key = sk.get('key')
            mm = meta.get(key) or m
            # 真名
            sname = (mm or {}).get('skin_name')
            if sname and sk.get('label') != sname:
                sk['label'] = sname
                stat['label'] += 1
            # 皮肤模板字段
            t = by_painting.get(key) or by_painting.get(sk.get('painting'))
            if t:
                if t.get('desc') and sk.get('desc') != t['desc']:
                    sk['desc'] = t['desc']
                    stat['desc'] += 1
                if t.get('shop_id') is not None and sk.get('shopId') != t['shop_id']:
                    sk['shopId'] = t['shop_id']
                    stat['shopId'] += 1
                # illustrator 在模板里是**整数 ID**（实测多为 -1），不是名字
                # ⇒ 只接受正整数，-1 视为「未设置」不写入
                il = t.get('illustrator')
                if isinstance(il, int) and il > 0 and sk.get('illustrator') != il:
                    sk['illustrator'] = il
                    stat['illustrator'] += 1
            if mm and mm.get('voice_actor_name') and sk.get('voiceActor') != mm['voice_actor_name']:
                sk['voiceActor'] = mm['voice_actor_name']

    print(f'ships={len(ships)}  skins={total_skins}')
    print('回填统计:')
    for k, v in stat.items():
        print(f'  {k:14s} {v}')

    if dry:
        print('\n[dry-run] 未写盘')
        return

    bak = IDX + '.bak-meta'
    if not os.path.exists(bak):
        io.open(bak, 'w', encoding='utf-8').write(io.open(IDX, encoding='utf-8').read())
        print(f'  备份 {bak}')
    io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1))

    # 同步 index.js（页面实际加载它）
    js = os.path.join(GV, 'index.js')
    if os.path.isfile(js):
        import re
        raw = io.open(js, encoding='utf-8').read()
        mo = re.match(r'^([\s\S]*?=\s*)(\{[\s\S]*\})(\s*;?\s*)$', raw)
        if mo:
            io.open(js, 'w', encoding='utf-8', newline='\n').write(
                mo.group(1) + json.dumps(idx, ensure_ascii=False) + (mo.group(3) or ';'))
            print(f'  已同步 index.js ({os.path.getsize(js)//1024} KB)')
        else:
            print('  ⚠️ index.js 结构不匹配，未同步')
    print(f'  已写入 {IDX} ({os.path.getsize(IDX)//1024} KB)')


if __name__ == '__main__':
    main()
