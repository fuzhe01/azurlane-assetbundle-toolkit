#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_skin_cfg.py — 导出 `ship_skin_cfg.json`：skin key → 皮肤级配置（当前只有 l2d_ignore_drag）

## 为什么需要（2026-12-12，audit-d33-gate 发现）
页面 `index.html:13461` 调 `window.__skinCfgOf(sk.key)`，但该函数**零定义**
⇒ `cfg` 恒 null ⇒ `CheckStopDrag` 恒 false ⇒ 真源 `live2d.lua:1268-1273` 的
「l2d_ignore_drag==1 的皮肤，播动作前强制结束拖动」永不生效。
页面注释 `:7774-7777` 自己写明这是「等产物」的有意缺口。

## 数据源（现成）
`inputs/azdata/ship_skin_template.json`：`id` → `l2d_ignore_drag`、`prefab`（= skin key）
实测全库 4 行 `l2d_ignore_drag=1`：205015(yilishabai_6) / 307014 / 404041 / 702042

## 产物
`Output/gallery_v2/ship_skin_cfg.json`：
```json
{"yilishabai_6": {"l2d_ignore_drag": 1}, ...}
```
只导出**有非默认值**的 skin（默认 0 不写，保持产物小）。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P

ROOT = P.ROOT
SKIN_T = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_skin_cfg.json')


def main():
    apply = '--apply' in sys.argv
    d = json.load(io.open(SKIN_T, encoding='utf-8'))
    rows = d if isinstance(d, list) else list(d.values())

    out = {}
    n_hit = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        v = r.get('l2d_ignore_drag')
        if v != 1:
            continue
        n_hit += 1
        key = r.get('prefab') or r.get('painting') or ''
        key = str(key).strip()
        if not key:
            print(f'  ⚠️ id={r.get("id")} 有 l2d_ignore_drag=1 但无 prefab/painting ⇒ 跳过')
            continue
        out[key] = {'l2d_ignore_drag': 1}

    print(f'l2d_ignore_drag=1 的行: {n_hit}')
    print(f'导出 skin 数: {len(out)}')
    for k in sorted(out):
        print(f'  {k}: {json.dumps(out[k], ensure_ascii=False)}')

    if apply:
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
        print(f'[APPLY] {OUT}  ({os.path.getsize(OUT)} B)')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
