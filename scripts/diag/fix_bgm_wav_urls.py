#!/usr/bin/env python3
"""BGM_flac 被删后，把 bgm.json 的曲目 url 从 .flac 改指向盘上现存的源 .wav。

## 背景（2026-12-06 审计）
`Output/Audio/BGM_flac/*.flac` 561 首已删，但 `Output/Audio/BGM/*.wav` 561/561 同名存在。
`bgm.json` 的 url 字段写死 `../Audio/BGM_flac/<stem>.flac` ⇒ 页面全 404。
重新跑 `build_bgm_index.py` 会丢 40 首中文名 + 10 张专辑（依赖已不存在的
`.diag/sharecfg_re/lua_json/music_collect_config.json`），属回退，故走**纯字段替换**。

## 硬约束（分支 H）
1. 每条 url 的目标 wav 必须真实存在，任一不存在 ⇒ 整体退出，不落盘。
2. 只改 url 字段，其它字段（中文名/专辑/出处/dur/size）逐字保留。
3. 备份原文件后再写；写盘用 wb（避免 CRLF 漂移）。
4. 判据：改后 561/561 url HTTP 200（用 --verify 复验）。

用法:
  py -3 scripts/diag/fix_bgm_wav_urls.py            # 备份 + 替换
  py -3 scripts/diag/fix_bgm_wav_urls.py --dry-run  # 只预览不改
"""
import argparse
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
BGM_JSON = os.path.join(ROOT, 'Output', 'gallery_v2', 'bgm.json')
BGM_DIR = os.path.join(ROOT, 'Output', 'Audio', 'BGM')
BAK = BGM_JSON + '.bak-flac2wav-20261206'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    raw = open(BGM_JSON, encoding='utf-8').read()
    d = json.loads(raw)
    tracks = d.get('tracks') or []
    print('曲目数:', len(tracks))

    new_urls, missing = [], []
    for t in tracks:
        url = t.get('url', '')
        stem = os.path.splitext(t.get('file', ''))[0]
        wav = os.path.join(BGM_DIR, stem + '.wav')
        if not os.path.isfile(wav):
            missing.append(t.get('file'))
            continue
        # 只换目录与扩展名，保持 ../Audio/... 的相对写法
        new_urls.append((url, '../Audio/BGM/' + stem + '.wav'))

    if missing:
        print(f'[FAIL] {len(missing)} 首找不到同名 wav ⇒ 整体退出，不落盘: {missing[:5]}')
        return 2
    print(f'[OK] {len(new_urls)}/{len(tracks)} 首同名 wav 全存在')

    if a.dry_run:
        print('[dry-run] 不改文件。前 3 条:')
        for old, new in new_urls[:3]:
            print(f'  {old}  ->  {new}')
        return 0

    # 备份（wb 保留原字节）
    if not os.path.exists(BAK):
        shutil.copyfile(BGM_JSON, BAK)
        print('备份:', os.path.basename(BAK))

    # 精确替换：只在 JSON 对象里改 url，其它字段不动
    for t, (old, new) in zip(tracks, new_urls):
        t['url'] = new
    blob = json.dumps(d, ensure_ascii=False, indent=2)
    with open(BGM_JSON, 'wb') as f:
        f.write(blob.encode('utf-8'))
    print(f'[OK] 已写回 {len(new_urls)} 条 url（flac -> wav）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
