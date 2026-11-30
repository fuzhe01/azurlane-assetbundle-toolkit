#!/usr/bin/env python3
"""移除 model3.json 里的 LipSync 组（全库批量）。

## 为什么
`fix_model3.py` 会硬编码生成 `Groups: [{Name:"LipSync", Ids:["ParamMouthOpenY"]}]`
（SIREN 的产物没有这个组）。一旦存在：
  pixi-live2d-display 取 `getLipSyncParameters()` ⇒ `setEffectIds(..., lipSyncIds)`
  ⇒ **Cubism Core 把该参数从动作曲线求值中排除** ⇒ 动作里的张嘴全丢。
实测：feiteliekaer_4 的 touch_idle3，移除后 mouth 值 0 → 1。

## 真源依据
游戏口型由 `CubismCriSrcMouthInput`（live2d.lua:1504 AttachToAnalyzer）
音频包络驱动，**只在语音时产生值**；无语音时不该有任何东西压住曲线。

## 用法
  py -3 scripts/diag/strip_lipsync_group.py --check      # 只统计，不改
  py -3 scripts/diag/strip_lipsync_group.py --apply      # 就地修改（带 .bak）
  py -3 scripts/diag/strip_lipsync_group.py --restore    # 从 .bak 恢复
"""
import argparse
import glob
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')
BAK = '.bak-lipsync'


def model_files():
    return sorted(glob.glob(os.path.join(L2D, '*', '*.model3.json')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', action='store_true')
    args = ap.parse_args()
    if not (args.check or args.apply or args.restore):
        ap.error('必须给 --check / --apply / --restore')

    files = model_files()
    n_have = n_changed = n_skip = 0
    for p in files:
        if args.restore:
            b = p + BAK
            if os.path.exists(b):
                shutil.copy2(b, p)
                n_changed += 1
            continue
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            n_skip += 1
            continue
        g = d.get('Groups') or []
        if not any(x.get('Name') == 'LipSync' for x in g):
            continue
        n_have += 1
        if args.check:
            continue
        b = p + BAK
        if not os.path.exists(b):
            shutil.copy2(p, b)
        d['Groups'] = [x for x in g if x.get('Name') != 'LipSync']
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        n_changed += 1

    if args.check:
        print('含 LipSync 组的模型: %d / %d（跳过解析失败 %d）' % (n_have, len(files), n_skip))
    elif args.apply:
        print('已移除 LipSync 组: %d 个（原含 %d，跳过 %d）' % (n_changed, n_have, n_skip))
    else:
        print('已从备份恢复: %d 个' % n_changed)


if __name__ == '__main__':
    main()
