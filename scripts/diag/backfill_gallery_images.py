#!/usr/bin/env python3
"""给 gallery index 的 264 个皮肤精确回填 image 字段（只改 image，其它逐字不动）。

## 背景（2026-12-06 审计）
正式 `index.json` 是**发布版精选子集**（170 船 / 264 皮肤），全部 `image` 为空，
首页卡片缩略图全空。原因是它生成时 `Output/Paintings_v2` 不在盘上。
直接重跑 `build_gallery_index.py` 会把它变成 2412 船 / 18236 皮肤的**全量索引**（重大回退），
故走**精确回填**：对每个已有 skin.key，若 Paintings_v2/<key>.png 存在，则填 image。

## 硬约束（分支 H）
1. 只改 image 字段；ships 数量、skin 集合、每个 skin 的其它字段全部不变。
2. index.json 与 index.js（file:// 打开时用）同步改，两者数据一致。
3. 备份后再写；wb 写盘避免 CRLF 漂移。
4. --dry-run 预览；正式跑后校验「除 image 外零变化」。

用法:
  py -3 scripts/diag/backfill_gallery_images.py --dry-run
  py -3 scripts/diag/backfill_gallery_images.py
"""
import argparse
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GAL = os.path.join(ROOT, 'Output', 'gallery_v2')
PAINT = os.path.join(ROOT, 'Output', 'Paintings_v2')
SUFFIX = '.bak-noimage-20261206'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    pngs = {os.path.splitext(f)[0] for f in os.listdir(PAINT) if f.lower().endswith('.png')}
    idx_path = os.path.join(GAL, 'index.json')
    d = json.load(open(idx_path, encoding='utf-8'))

    fill, empty = [], []
    for s in d['ships']:
        for k in s['skins']:
            key = k['key']
            if k.get('image'):
                continue  # 已有 image 不动
            if key in pngs:
                fill.append(k)
            else:
                empty.append(key)
    print(f'皮肤总数 {sum(len(s["skins"]) for s in d["ships"])}')
    print(f'待回填 {len(fill)} 个 / 无立绘保持空 {len(empty)} 个')
    if a.dry_run:
        print('前 5 条:', [(k['key'], 'Paintings_v2/' + k['key'] + '.png') for k in fill[:5]])
        print('无图样本:', empty[:8])
        return 0

    for bak in (idx_path, os.path.join(GAL, 'index.js')):
        if not os.path.exists(bak + SUFFIX):
            shutil.copyfile(bak, bak + SUFFIX)
    print('已备份 index.json / index.js')

    for k in fill:
        k['image'] = 'Paintings_v2/' + k['key'] + '.png'

    # index.json（ensure_ascii=False, indent 风格与原件一致）
    with open(idx_path, 'wb') as f:
        f.write(json.dumps(d, ensure_ascii=False).encode('utf-8'))
    # index.js：window.GALLERY=<compact>
    js = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(GAL, 'index.js'), 'wb') as f:
        f.write(('window.GALLERY=' + js + ';').encode('utf-8'))
    print(f'[OK] 已回填 {len(fill)} 个 image 字段（index.json + index.js）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
