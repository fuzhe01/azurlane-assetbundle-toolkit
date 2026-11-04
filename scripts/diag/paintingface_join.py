#!/usr/bin/env python3
"""最终验证：`paintingface` 贴图 ↔ `ship_skin_expression.json` 编号是否可对接。

## 现在手上的三层（缺一层补齐了）
```
① 状态 → 编号    ship_skin_expression.json   {"battle":"4", "touch2":"1", ...}
② 编号 → 贴图    Output/Paintingface/{model}_{编号}.png     ← 本轮补齐
③ 贴图 → 画面    立绘合成时替换脸部区域
```

## 判据
1. `expression` 表里某模型用到的编号集合 ⊆ 该模型的 PNG 编号集合
2. PNG 文件名解析出的模型名能反查回 `expression` 的 painting
3. 抽样核对若干模型的「用到的编号 vs 实际有的 PNG」

## 注意（必须写清楚，防止误用）
`paintingface` 是**静态立绘换脸**，不是 Live2D 表情：
```
paintingface/aersasi_2: 16 个贴图，全部 646×466，名 "2","7","9","11","14"
live2d/aersasi_2:        2 个贴图，4096×4096 + 2048×2048，名 texture_00/01
```
尺寸差 6~8 倍、命名规则不同 ⇒ 两者是**两套独立机制**。

用法:
  py -3 scripts/diag/paintingface_join.py
"""
import os
import re
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

EXP = r'D:\AzurLaneData\CN\ShareCfg\ship_skin_expression.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', type=int, default=8)
    a = ap.parse_args()

    face_out = os.path.join(P.OUT, 'Paintingface')
    if not os.path.isdir(face_out):
        print(f'✗ 未提取: {face_out}\n  先跑 py -3 scripts/extract_paintingface.py')
        return 2

    # 解析 PNG → {模型: {编号}}
    png = collections.defaultdict(set)
    bad = []
    for fn in os.listdir(face_out):
        if not fn.endswith('.png'):
            continue
        stem = fn[:-4]
        # 文件名形如 `{model}_{编号}.png`；模型名本身可能含 `_数字`（如 ougen_8）
        # 判据：最后一个 `_` 之后必须是纯数字才是编号
        m = re.match(r'^(.*)_(\d+)$', stem)
        if not m:
            bad.append(fn)
            continue
        png[m.group(1)].add(int(m.group(2)))

    print('=' * 88)
    print('paintingface 贴图 ↔ expression 编号 对接验证')
    print('=' * 88)
    print(f'PNG {sum(len(v) for v in png.values())} 张 / 模型 {len(png)} 个')
    if bad:
        print(f'⚠️ 无法解析编号的文件 {len(bad)} 个: {bad[:5]}')

    # expression 表
    with open(EXP, encoding='utf-8') as f:
        exp = json.load(f)

    # 逐模型比对
    n_checked = 0
    n_subset_ok = 0
    missing_cases = []
    for key, v in exp.items():
        if not isinstance(v, dict):
            continue
        paint = v.get('painting')
        if not paint or paint not in png:
            continue
        used = set()
        for kk, vv in v.items():
            if kk.endswith('_replace') or not isinstance(vv, str):
                continue
            if vv.isdigit():
                used.add(int(vv))
        if not used:
            continue
        n_checked += 1
        have = png[paint]
        if used <= have:
            n_subset_ok += 1
        else:
            missing_cases.append((paint, sorted(used), sorted(have)))

    print(f'\n【判据】expression 用到的编号 ⊆ 该模型的 PNG 编号')
    print(f'  可比对模型 {n_checked}')
    print(f'  ✅ 全部覆盖 {n_subset_ok}')
    print(f'  ⚠️ 有缺号 {len(missing_cases)}')
    for p, u, h in missing_cases[:a.samples]:
        print(f'    {p}: 用到 {u} / 有 {h}')

    # 抽样展示「状态→编号→文件」完整链
    print('\n【完整链示例】（状态 → 编号 → PNG 文件）')
    shown = 0
    for key, v in exp.items():
        if shown >= 2 or not isinstance(v, dict):
            continue
        paint = v.get('painting')
        if paint not in png:
            continue
        print(f'\n  ▌{paint}（key={key}）')
        for kk in ('default', 'battle', 'home', 'headtouch', 'touch', 'touch2', 'unlock'):
            vv = v.get(kk)
            if isinstance(vv, str) and vv.isdigit():
                f = os.path.join(face_out, f'{paint}_{vv}.png')
                ok = os.path.isfile(f)
                print(f'     {kk:<12} → 编号 {vv} → {paint}_{vv}.png  {"✅ 存在" if ok else "❌ 缺"}')
        shown += 1

    # 与 Live2D 的边界（防止误用）
    print('\n' + '=' * 88)
    print('⚠️ 边界：paintingface 服务**静态立绘**，不是 Live2D')
    l2d = os.path.join(P.AB, 'live2d')
    l2d_models = set(os.listdir(l2d)) if os.path.isdir(l2d) else set()
    both = sorted(set(png) & l2d_models)
    print(f'  与 live2d 同名模型 {len(both)} 个（同名≠同用途）')
    print(f'  实证：paintingface/aersasi_2 = 16 张 646×466（名 "2","7","9","11"）')
    print(f'        live2d/aersasi_2      =  2 张 4096×4096 + 2048×2048（名 texture_00/01）')
    print(f'  ⇒ 尺寸差 6~8 倍、命名规则不同 ⇒ 两套独立机制')
    print(f'  ⇒ Live2D 的表情不走贴图切换，本目录补的是**立绘换脸**这一层')
    return 0


if __name__ == '__main__':
    sys.exit(main())
