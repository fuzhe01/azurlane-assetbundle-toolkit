#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_para_range.py — 导出参数量程表 `ship_para_range.json`（V17-b 缺口① 数据段）

## 为什么需要（2026-12-12，C# 反汇编 + Lua 真源双向确认）
真源 `live2dpainting.lua:169-175`：
```lua
if slot0.live2dData:GetShipSkinConfig().l2d_para_range ~= nil
   and type(slot2) == "table" then
    for slot6, slot7 in pairs(slot2) do
        slot0.liveCom:SetParaRange(slot6, slot7)      -- → C# paraRanges[name] = [min,max]
```
C# 侧 `FixedReactRange`（RVA 0x3B83D97）是**唯一消费者**：
react 激活时把参数硬钳进 `[min,max]`。

**我们整条链缺三段**：① 数据（本脚本）② 钳制 ③ react 门控（reactMotions）。
本脚本只做 ①，且**不动任何既有产物**（新写一个独立 json），风险最低。

## 数据源（权威）
`inputs/azdata/azdata_ship_skin_template.json` 的 `l2d_para_range` **字典形态**行
（真源 `type()=="table"` 只认字典）。
⚠️ **不要用 `ship_skin_template.json`**：那份的 95 个非空值是**字符串**
（如 `"ParamEyeBallY"`），语义不同，真源会全部跳过。

## 映射
皮肤表行的 `painting` 字段 = **模型 key**（与 `ship_l2d_map.json` 顶层键同域）。
实测：94 条有效量程 → 94 个模型，其中 88 个是有 Live2D 的皮肤。

## 产物
`Output/gallery_v2/ship_para_range.json`：
```json
{"hailunna_4": {"ParamAngleX": [-15, 15], ...}, ...}
```
"""
import io
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P

ROOT = P.ROOT
SRC = os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_para_range.json')


def main():
    apply = '--apply' in sys.argv
    d = json.load(open(SRC, encoding='utf-8'))
    rows = d if isinstance(d, list) else list(d.values())

    by_model = defaultdict(dict)
    n_rows = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        pr = r.get('l2d_para_range')
        if not isinstance(pr, dict) or not pr:
            continue
        n_rows += 1
        model = str(r.get('painting') or '').strip()
        if not model:
            continue
        for param, rng in pr.items():
            if not isinstance(rng, list) or len(rng) != 2:
                continue
            try:
                lo, hi = float(rng[0]), float(rng[1])
            except (TypeError, ValueError):
                continue
            if lo > hi:
                lo, hi = hi, lo
            by_model[model][str(param)] = [lo, hi]

    print('有效 l2d_para_range 行: %d' % n_rows)
    print('聚合后模型数: %d' % len(by_model))
    n_params = sum(len(v) for v in by_model.values())
    print('参数条目总数: %d' % n_params)
    for k in sorted(by_model)[:5]:
        print('  %-18s %s' % (k, json.dumps(by_model[k], ensure_ascii=False)[:96]))

    if apply:
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(by_model, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
        print('[APPLY] %s  (%d B)' % (OUT, os.path.getsize(OUT)))
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
