#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_l2d_baked.py — 单模型烘焙（对标 SIREN `scripts/extract.js` 的产物形态）

## 为什么需要
现在 Live2D 的数据分散在**全库单文件**里：
```
motion_chain.json        64.8 MB  （264 模型）
ship_l2d_map.json         1.7 MB  （142 模型）
moc3_param_ranges.json    5.7 MB  （全库）
l2d_behavior/*.json      42.5 MB  （已按模型分，132 个）
```
⇒ 打开**任何一个**模型，页面都要下 64.8 MB 的 motion_chain。
⇒ 单模型中位数只有 128 KB，却被 65 MB 的文件拖住。

SIREN 的做法：`models/<角色>/<skin_id>/<skin_id>.interaction.json`（单模型 2.8 MB），
一次提取即完整、自包含。

## 产物（对标 SIREN，按模型分文件）
```
Output/Live2D/<model>/<model>.defaults.json    {pid: {min,max,default}}     ← SIREN .defaults.json
Output/Live2D/<model>/<model>.l2d.json         {skin_id, zones, rows, ...}  ← SIREN .l2d.json
Output/Live2D/<model>/<model>.interaction.json {clips, animator, chain, ...} ← SIREN .interaction.json
```
⚠️ 只做**数据重组**，不生成新数据、不改变任何数值。

## 数据来源（全部是现有产物，逐字段搬运）
| 目标文件 | 来源 |
|---|---|
| `.defaults.json` | `moc3_param_ranges.json[model]`（与 SIREN 逐值一致 478/478，已验证） |
| `.l2d.json` | `ship_l2d_map.json[model]` + `ship_para_range.json[model]` |
| `.interaction.json` | `motion_chain.json.models[model]` + `l2d_behavior/<model>.json` |

## 用法
```
py -3 scripts/build_l2d_baked.py --model feiteliekaer_4      # 单模型
py -3 scripts/build_l2d_baked.py --all                        # 全库
py -3 scripts/build_l2d_baked.py --model X --check            # 只校验不写
```
"""
import argparse
import json
import os
import sys

R = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(R, 'Output', 'gallery_v2')
L2D = os.path.join(R, 'Output', 'Live2D')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def load(p):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def build_defaults(model, ranges):
    """moc3_param_ranges[model] → {pid: {min,max,default}}（去掉 repeat 等非必要字段）"""
    src = (ranges or {}).get(model)
    if not isinstance(src, dict):
        return None
    out = {}
    for pid, r in src.items():
        if not isinstance(r, dict):
            continue
        rec = {}
        for k in ('min', 'max', 'default'):
            if k in r:
                rec[k] = r[k]
        if rec:
            out[pid] = rec
    return out or None


def build_l2d(model, rows_map, para_range):
    """ship_l2d_map[model] + ship_para_range[model] → 交互配置

    ⚠️ 2026-12-13：**允许 rows 为空**。
    实测 264 个模型里 133 个没有 l2d_behavior，其中 122 个连 ship_l2d_map 也是空数组
    ⇒ 它们**本来就没有交互区**（无互动皮肤），不是数据缺失。
    只要 defaults 或 interaction 有数据，就该烘焙；rows=[] 是合法状态。
    """
    rows = (rows_map or {}).get(model)
    if not isinstance(rows, list):
        rows = []
    out = {
        'model': model,
        'rows': rows,
        'paraRange': (para_range or {}).get(model) or {},
    }
    return out


def build_interaction(model, chain_models, beh):
    """motion_chain.models[model] + l2d_behavior/<model>.json → 动作/状态/交互全量"""
    mc = (chain_models or {}).get(model) or {}
    b = beh or {}
    out = {}
    # ① 来自 motion_chain（模型级）
    for k in ('idle_groups', 'switch_params', 'state_params', 'state_set_by_group',
              'state_sets', 'state_sets_rel', 'durations', 'chain',
              'clip_state_carry', 'gated_params'):
        if k in mc:
            out[k] = mc[k]
    # ② 来自 l2d_behavior（模型级）
    for k in ('zones', 'motions', 'stateParams', 'counts'):
        if k in b:
            out[k] = b[k]
    if not out:
        return None
    out['model'] = model
    return out


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)
    return os.path.getsize(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', help='单个模型名')
    ap.add_argument('--all', action='store_true', help='全库')
    ap.add_argument('--check', action='store_true', help='只校验不写')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    if not args.model and not args.all:
        ap.print_help()
        return 1

    print('加载数据源…')
    ranges = load(os.path.join(G, 'moc3_param_ranges.json')) or {}
    rows_map = load(os.path.join(G, 'ship_l2d_map.json')) or {}
    para_range = load(os.path.join(G, 'ship_para_range.json')) or {}
    chain = load(os.path.join(G, 'motion_chain.json')) or {}
    chain_models = chain.get('models') or {}
    print('  moc3_param_ranges: %d 模型' % len(ranges))
    print('  ship_l2d_map:      %d 模型' % len(rows_map))
    print('  ship_para_range:   %d 模型' % len(para_range))
    print('  motion_chain:      %d 模型' % len(chain_models))

    # 目标模型 = 三个来源的并集
    if args.model:
        models = [args.model]
    else:
        models = sorted(set(ranges) | set(rows_map) | set(chain_models))

    print()
    print('目标模型: %d 个' % len(models))
    print()

    ok = skip = 0
    tot_bytes = 0
    details = []
    for m in models:
        beh = load(os.path.join(G, 'l2d_behavior', m + '.json'))
        d = build_defaults(m, ranges)
        l = build_l2d(m, rows_map, para_range)
        i = build_interaction(m, chain_models, beh)
        parts = {'defaults': d, 'l2d': l, 'interaction': i}
        # 跳过条件：defaults 和 interaction 都拿不到（rows 可为空）
        if d is None and i is None:
            skip += 1
            if args.verbose:
                print('  SKIP %-24s defaults 与 interaction 都缺' % m)
            continue
        # 补齐 None 的为合法空对象
        if parts['l2d'] is None:
            parts['l2d'] = {'model': m, 'rows': [], 'paraRange': {}}
        if parts['defaults'] is None:
            parts['defaults'] = {}
        if parts['interaction'] is None:
            parts['interaction'] = {'model': m}
        base = os.path.join(L2D, m)
        sizes = {}
        if not args.check:
            for name, obj in parts.items():
                sizes[name] = write_json(os.path.join(base, '%s.%s.json' % (m, name)), obj)
        else:
            for name, obj in parts.items():
                sizes[name] = len(json.dumps(obj, ensure_ascii=False).encode('utf-8'))
        ok += 1
        tot_bytes += sum(sizes.values())
        details.append((m, sizes))
        if args.verbose or args.model:
            print('  OK   %-24s defaults=%dKB l2d=%dKB interaction=%dKB'
                  % (m, sizes['defaults'] // 1024, sizes['l2d'] // 1024,
                     sizes['interaction'] // 1024))

    print()
    print('=== 汇总 ===')
    print('  成功: %d' % ok)
    print('  跳过: %d（数据源不全）' % skip)
    print('  产物合计: %.1f MB' % (tot_bytes / 1048576))
    if details:
        med = sorted(sum(s.values()) for _, s in details)[len(details) // 2]
        print('  单模型中位: %.0f KB' % (med / 1024))
        mx = max(details, key=lambda x: sum(x[1].values()))
        print('  最大单模型: %s %.1f MB' % (mx[0], sum(mx[1].values()) / 1048576))
    if args.check:
        print()
        print('（--check 模式：未写盘）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
