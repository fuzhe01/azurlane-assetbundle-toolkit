#!/usr/bin/env python3
"""ship_l2d.json → 前端可用的「交互区 → 行为」全局配置。

## 为什么需要这个工具（2026-11-02）

前端 `index.html` 里的 `STATE_TOGGLES` 是**手写的逐模型表**（§132，2026-10-20）。
实测只有 2 个模型接线（ougen_8 1 条、aersasi_2 1 条），而权威配置表 `ship_l2d.json`
有 **2506 条**、覆盖 **111 个模型**。

更关键的是：**区名与参数名并不总是同名**。实测 circle 类 252 条里：
  · 同名（可由 `TouchDragN → touch_dragN` 推断）185 条
  · **不同名 67 条** —— 靠规则永远猜不到，必须查表
    例：`TouchDrag17 → touch_drag30`、`TouchIdle15 → ParamLegLAngle`、`TouchDrag5 → xsqhpz3`

所以「按编号轮转」那套（dragGroupOf）在 67 条上是错的。本工具把这些落成数据表。

## 行为分类（`action_trigger` 决定）

| 类 | 判据 | 条数 | 前端动作 |
|---|---|---|---|
| `action` | `action_trigger.action` 非空 | 1782 | 「播这条 motion」 |
| `circle` | `action_trigger.circle == true` | 266 | 「拖拽驱动参数」 |
| `global` | 无触发且 `mode == 2` | 154 | 全身跟随（ParamAngleX/Y） |
| `type7` | `action_trigger.type == 7` | 22 | 特殊演出（ButtHeart/KissShow） |
| `none` | 其余 | 281 | 无触发 |

## 用法

    py -3 scripts/build_ship_l2d_map.py            # 写 Output/gallery_v2/ship_l2d_map.json
    py -3 scripts/build_ship_l2d_map.py --check    # 只校验，不写盘

产物被前端读作 `SHIP_L2D`，按模型 key 索引：

    { "ougen_8": [
        {"draw":"TouchDrag17","param":"ShoseOff","kind":"circle","range":[0,1]},
        {"draw":"TouchIdle9","action":"touch_idle3","kind":"action"},
        ... ] }

## 已知边界

- `ship_l2d.json` 覆盖 113 个 skin_id，能映射到模型名的 111 个（另 2 个皮肤表里没 painting）。
- 全库 Live2D 模型 262 个 ⇒ **覆盖率约 42%**，其余模型无定制配置，走通用逻辑。
- `parameter: "empty"` 是哨兵，不是真参数名。
"""
import os
import sys
import json
import argparse
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）

sys.stdout.reconfigure(encoding='utf-8')

SHARECFG = os.path.join(P.ROOT, 'inputs', 'azdata')          # 权威输入目录
OUT_PATH = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')


def _load(name):
    p = os.path.join(SHARECFG, name)
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def classify(row):
    """一条 ship_l2d 配置 → (kind, 附加字段)。"""
    at = row.get('action_trigger')
    if not isinstance(at, dict):
        at = {}
    if at.get('circle'):
        return 'circle', {'circle': True, 'target': at.get('target')}
    if at.get('action'):
        extra = {'action': at['action']}
        # down/focus 是「按下即播 / 聚焦时播」，与普通松手播放不同
        for k in ('down', 'focus'):
            if at.get(k):
                extra[k] = at[k]
        return 'action', extra
    if at.get('type') == 7:
        return 'type7', {'type': 7}
    if row.get('mode') == 2:
        return 'global', {}
    return 'none', {}


def build():
    l2d = _load('ship_l2d.json')
    skin = _load('ship_skin_template.json')

    # skin_id → painting（模型 key）
    id2paint = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        try:
            id2paint[int(k)] = v.get('painting') or ''
        except (TypeError, ValueError):
            pass

    by_model = defaultdict(list)
    unmapped = []
    for row in l2d.values():
        if not isinstance(row, dict):
            continue
        sid = row.get('ship_skin_id')
        key = id2paint.get(sid)
        if not key:
            unmapped.append(sid)
            continue
        kind, extra = classify(row)
        param = row.get('parameter')
        if param == 'empty':
            param = None
        entry = {'draw': row.get('draw_able_name') or '', 'kind': kind}
        if param:
            entry['param'] = param
        entry.update(extra)
        rng = row.get('range')
        if rng:
            entry['range'] = rng
        # 拖拽灵敏度：只在非空时带上，前端据此决定是否走位移驱动
        for k in ('offset_x', 'offset_y'):
            if row.get(k):
                entry[k] = row[k]
        by_model[key.lower()].append(entry)

    return dict(sorted(by_model.items())), sorted(set(unmapped))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只校验不写盘')
    args = ap.parse_args()

    if not os.path.isdir(SHARECFG):
        print(f'!! 缺权威输入目录 {SHARECFG}', file=sys.stderr)
        print('   ship_l2d.json / ship_skin_template.json 需放在 inputs/azdata/', file=sys.stderr)
        return 2

    data, unmapped = build()

    total = sum(len(v) for v in data.values())
    kinds = defaultdict(int)
    for rows in data.values():
        for e in rows:
            kinds[e['kind']] += 1

    print(f'模型 {len(data)} 个 / 配置 {total} 条')
    for k, n in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f'  {k:8} {n}')
    if unmapped:
        print(f'  ⚠️ 未映射 skin_id {len(unmapped)} 个: {unmapped}')

    if args.check:
        print('（--check 模式，未写盘）')
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    sz = os.path.getsize(OUT_PATH) / 1024
    print(f'产物: {OUT_PATH}  ({sz:.1f} KB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
