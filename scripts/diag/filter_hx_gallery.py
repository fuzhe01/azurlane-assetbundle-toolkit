#!/usr/bin/env python3
"""精确过滤画廊里的 26 个和谐（_hx）Live2D —— 只改 index.json/index.js 的目标字段。

## 背景（2026-12-06 用户明确要求）
"在接入美术资产的管线中就应该过滤和谐资源；现在已经接入的 26 个也精确过滤。"
权威白名单 = D:\\AzurLaneData\\CN\\ShareCfg\\l2dhx.json（26 键，源自
D:\\AzurLaneLuaScripts\\CN\\sharecfg\\l2dhx.lua:9-34，与盘上 26 个 _hx 模型 1:1）。

## 硬约束（safe-pipeline-fix-targeted-rerun 分支 H / backfill 先例）
1. 绝不重跑 build_gallery_index.py（会把 170 船/264 皮肤变 2412 船/18236 皮肤）。
2. 判据 = key 以 _hx 结尾 AND 去后缀在白名单 AND label 含"和谐版" AND live2d 非空；
   三条件缺一即报错退出（防误删正常皮肤 / 防白名单漂移）。
3. 只改：ships[].skins 移除目标项、live2dSkins/spineSkins 去目标 key、
   counts.skins/live2d/with_voice/voice_skins 重算；其它字段逐字不动。
4. z23 特例：发布子集里只有 z23_hx 一个皮肤，移除后整船摘除（台账记一笔）。
5. 备份 + wb 写盘 + 台账落盘。

用法:
  py -3 scripts/diag/filter_hx_gallery.py --dry-run
  py -3 scripts/diag/filter_hx_gallery.py
"""
import argparse
import json
import os
import shutil
import sys
import datetime as dt

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GAL = os.path.join(ROOT, 'Output', 'gallery_v2')
WHITE = os.path.join(ROOT, 'inputs', 'gamecfg', 'l2dhx.json')  # 权威白名单已入库（源 l2dhx.lua:9-34）
IDX = os.path.join(GAL, 'index.json')
JS = os.path.join(GAL, 'index.js')
SUFFIX = '.bak-pre-hxfilter-20261206'
LEDGER = os.path.join(ROOT, 'docs', 'audit', 'hx_filter_ledger_20261206.md')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    white = set(json.load(open(WHITE, encoding='utf-8')).keys())
    d = json.load(open(IDX, encoding='utf-8'))
    print(f'白名单 {len(white)} 键 / 索引皮肤 {sum(len(s["skins"]) for s in d["ships"])}')

    targets = []       # (ship_id, key)
    anomalies = []
    for s in d['ships']:
        for k in s['skins']:
            key = k['key']
            if key.endswith('_hx'):
                base = key[:-3]
                label_ok = '和谐版' in (k.get('label') or '')
                live_ok = bool(k.get('live2d'))
                if base in white and label_ok and live_ok:
                    targets.append((s['id'], key, k.get('label')))
                else:
                    anomalies.append((key, base in white, label_ok, live_ok))
            # 基础皮肤（如 jialisuoniye_3）在白名单里是正常的——它就是保留的本体，
            # 只有带 _hx 后缀的才是要过滤的和谐版。不把基础皮肤判异常。

    print(f'待过滤 {len(targets)} 个 / 异常 {len(anomalies)} 个')
    for x in anomalies[:10]:
        print('  异常:', x)
    if len(targets) != len(white):
        print(f'[FAIL] 待过滤数 {len(targets)} != 白名单数 {len(white)}，整体退出不落盘')
        return 2
    if anomalies:
        print('[FAIL] 有异常样本，整体退出不落盘')
        return 2
    tkeys = {t[1] for t in targets}
    if not tkeys.issubset(set(white) | {w + '_hx' for w in white}):
        print('[FAIL] 目标 key 越出白名单，退出')
        return 2

    if a.dry_run:
        print('[dry-run] 不改文件。清单:')
        for sid, key, label in sorted(targets):
            print(f'  {sid:26s} {key:28s} {label}')
        return 0

    # 备份
    for p in (IDX, JS):
        if not os.path.exists(p + SUFFIX):
            shutil.copyfile(p, p + SUFFIX)
    print('已备份 index.json / index.js')

    # 精确删除 + 重算 counts（只动目标字段）
    empty_ships = []
    for s in d['ships']:
        before = len(s['skins'])
        s['skins'] = [k for k in s['skins'] if k['key'] not in tkeys]
        for arr in ('live2dSkins', 'spineSkins'):
            if arr in s:
                s[arr] = [x for x in s[arr] if x not in tkeys]
        if before > 0 and not s['skins']:
            empty_ships.append(s['id'])
    # z23 特例：只摘除"因本次过滤才变空"的船。
    # 原本就 0 皮肤的秘书舰 NPC 卡（lingyangzhe32_3/tansuozhe32_3/tbniang）不是本次目标，必须保留。
    orig_empty = {s['id'] for s in json.load(open(IDX + SUFFIX, encoding='utf-8'))['ships']
                  if not s['skins']}
    d['ships'] = [s for s in d['ships'] if s['skins'] or s['id'] in orig_empty]

    d['counts']['skins'] = sum(len(s['skins']) for s in d['ships'])
    d['counts']['live2d'] = sum(1 for s in d['ships'] for k in s['skins'] if k.get('live2d'))
    d['counts']['with_voice'] = sum(1 for s in d['ships'] if s.get('voiceCount'))
    d['counts']['voice_skins'] = sum(1 for s in d['ships'] for k in s['skins'] if k.get('voiceCount'))

    with open(IDX, 'wb') as f:
        f.write(json.dumps(d, ensure_ascii=False).encode('utf-8'))
    js = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    with open(JS, 'wb') as f:
        f.write(('window.GALLERY=' + js + ';').encode('utf-8'))
    print(f'[OK] 已移除 {len(targets)} 个 _hx，摘除 0 皮肤船 {empty_ships}')
    print(f'  counts: skins={d["counts"]["skins"]} live2d={d["counts"]["live2d"]}')

    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, 'w', encoding='utf-8') as f:
        f.write('# 和谐资源过滤台账 — 2026-12-06\n\n')
        f.write(f'生成时间: {dt.datetime.now():%Y-%m-%d %H:%M}\n')
        f.write(f'权威白名单: {WHITE}（26 键，源自 l2dhx.lua:9-34）\n')
        f.write(f'备份: index.json{SUFFIX} / index.js{SUFFIX}\n')
        f.write(f'移除 {len(targets)} 个，摘除 0 皮肤船: {empty_ships}\n\n')
        f.write('| ship | key | label |\n|---|---|---|\n')
        for sid, key, label in sorted(targets):
            f.write(f'| {sid} | {key} | {label} |\n')
    print('台账:', LEDGER)
    return 0


if __name__ == '__main__':
    sys.exit(main())
