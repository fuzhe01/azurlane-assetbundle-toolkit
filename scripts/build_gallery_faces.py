#!/usr/bin/env python3
"""给 gallery index.json 补 `faces` 字段：静态立绘的表情差分列表。

## 为什么需要（2026-12-08，用户第 4 条）
用户原话：
> 「live2d 的参数部件栏的表情选项其实不该应用到动态的 live2d 上，而是该 live2d 对应的
>   静态立绘有表情差分选项，是静态立绘有表情差分，这是我们之前提取静态立绘的经验之一。」

现状问题：
- `__l2ExprSet()` 把一个 `/Paintingface/<key>_<idx>.png`（脸部贴片）**盖在 Live2D 画布上**
  ⇒ 2D 贴片叠在 3D 模型上，观感错乱（且 feiteliekaer_4 在 Paintingface 里**根本没有**对应贴片）
- 而 `Output/Paintings_v2/` 里**已经有完整的表情差分立绘**：
  `<key>_faceN.png`，14276 个文件 / 2291 个皮肤，每张都是**合成好的整幅立绘**

⇒ 正确做法：表情切换发生在**静态立绘**视图，直接换 `<key>_faceN.png`。

## 编号陷阱（实测）
```
feiteliekaer_4 : [1,2,3,4,5,6]        ← 从 1 开始
aerbeituo     : [0,1,2,3,4,5,6,7]    ← 从 0 开始
前 500 个里有 51 个不连续/不从 1 开始
```
⇒ **必须枚举盘上实际文件**，不能假设 `range(1, n+1)`。

## 用法
  py -3 scripts/build_gallery_faces.py            # 写入
  py -3 scripts/build_gallery_faces.py --dry-run  # 只统计
"""
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV2 = os.path.join(ROOT, 'Output', 'Paintings_v2')
IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')

PAT = re.compile(r'^(.+?)_face(\d+)\.png$')


def main():
    dry = '--dry-run' in sys.argv

    # 1) 扫盘：key -> [序号...]
    by_key = defaultdict(list)
    for f in os.listdir(PV2):
        m = PAT.match(f)
        if m:
            by_key[m.group(1)].append(int(m.group(2)))
    for k in by_key:
        by_key[k].sort()
    print(f'盘上 face 差分: {len(by_key)} 个皮肤 / '
          f'{sum(len(v) for v in by_key.values())} 个文件')

    # 2) 读 index
    idx = json.load(io.open(IDX, encoding='utf-8'))
    ships = idx.get('ships') or []
    print(f'index.json ships: {len(ships)}')

    # 3) 给每个 skin 补 faces
    hit = miss = 0
    added = 0
    for ship in ships:
        for sk in (ship.get('skins') or []):
            key = sk.get('key')
            if not key:
                continue
            nums = by_key.get(key)
            if not nums:
                # 也试 painting 字段（部分 skin 的 key 与立绘文件名不同）
                p = sk.get('painting')
                if p:
                    nums = by_key.get(p)
            if nums:
                sk['faces'] = [f'Paintings_v2/{key}_face{n}.png' for n in nums]
                hit += 1
                added += len(nums)
            else:
                miss += 1
    print(f'  命中 face: {hit} 个皮肤（{added} 张图）  无 face: {miss}')

    # 4) 同时挂到 variants（换装变体可能也带 face）
    var = idx.get('variants') or []
    vhit = 0
    for v in var:
        key = v.get('key')
        if not key:
            continue
        nums = by_key.get(key)
        if nums:
            v['faces'] = [f'Paintings_v2/{key}_face{n}.png' for n in nums]
            vhit += 1
    print(f'  variants 命中: {vhit} / {len(var)}')

    if dry:
        print('\n[dry-run] 未写盘')
        return

    # 5) 写盘（保持原格式：缩进 1，中文不转义）
    bak = IDX + '.bak-faces'
    if not os.path.exists(bak):
        io.open(bak, 'w', encoding='utf-8').write(
            io.open(IDX, encoding='utf-8').read())
        print(f'  备份: {bak}')
    io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1))
    print(f'  已写入 {IDX}  ({os.path.getsize(IDX)//1024} KB)')

    # 6) 同步 index.js（页面实际加载的是它）
    js = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.js')
    if os.path.isfile(js):
        raw = io.open(js, encoding='utf-8').read()
        m = re.match(r'^([\s\S]*?=\s*)(\{[\s\S]*\})(\s*;?\s*)$', raw)
        if m:
            payload = json.dumps(idx, ensure_ascii=False)
            io.open(js, 'w', encoding='utf-8', newline='\n').write(
                m.group(1) + payload + (m.group(3) or ';'))
            print(f'  已同步 index.js ({os.path.getsize(js)//1024} KB)')
        else:
            print('  ⚠️ index.js 结构不匹配，未同步（请人工检查）')


if __name__ == '__main__':
    main()
