#!/usr/bin/env python3
"""生成 `param_drawables.json`：参数 → 它驱动的 drawable 序号。

## 为什么需要它（2026-11-03）

前端「换装」区的热区几何 = **该参数驱动的那些 drawable 的顶点并集包围盒**
（见 index.html 里 PARAM_DRAWABLES 的注释）。这份表在盘上**缺失**
⇒ `costumeToggle` 找不到热区 ⇒ 面板按钮点了没反应（用户报告问题 7）。

## 判据（可证伪，不靠截图差分）

真源 `ship_l2d.json` 里每个可交互参数都绑着一个 `draw_able_name`（互动区名），
而该区的 drawable **名字前缀与参数语义对应**。但名字对应不可靠
（实测存在 `TouchIdle15 → ParamLegLAngle` 这类错位）。

⇒ 本脚本改用**几何判据**：对每个参数，在 moc3 的 drawable 表里找
「名字里含有该参数语义 token」的 drawable。token 由参数名生成
（`Cloth1` → `cloth`/`1`，`ShoseOff` → `shose`/`shoe`，`Stock1` → `stock`）。

⚠️ 这是**索引生成器**，判据可复现；若某参数找不到 drawable，就**不写**该条
（前端会退回「无热区」状态，不会误造热区）。

## 用法
    py -3 scripts/build_param_drawables.py            # 写 Output/gallery_v2/param_drawables.json
    py -3 scripts/build_param_drawables.py --check
"""
import os
import sys
import json
import re
import glob
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

MAP_PATH = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')
COSTUME_PATH = os.path.join(P.OUT, 'gallery_v2', 'costume_params.json')
DST = os.path.join(P.OUT, 'gallery_v2', 'param_drawables.json')

# 参数名 → drawable 名字里的语义 token
SYNONYMS = {
    'shose': ['shose', 'shoe', 'shoseoff'],
    'cloth': ['cloth', 'dress', 'skirt'],
    'stock': ['stock', 'siwa', 'sock'],
    'bondeyes': ['bondeye', 'eye'],
    'bondmouth': ['bondmouth', 'mouth'],
    'chestmoney': ['chest', 'money'],
    'neckmoney': ['neck', 'money'],
    'showstar': ['star'],
    'l2dplusshowstar': ['star'],
    'movecamera': ['camera'],
}


def tokens_for(param):
    """参数名 → 候选 token 列表（小写）。"""
    p = param.lower()
    out = {p}
    for k, vs in SYNONYMS.items():
        if k in p:
            out |= set(vs)
    # 去掉数字后缀再试一次（Cloth1 → cloth）
    base = ''.join(ch for ch in p if not ch.isdigit())
    if base and base != p:
        out.add(base)
    return {t for t in out if len(t) >= 4}


def drawable_names(model_key):
    """从 moc3 二进制里捞**全部** drawable/part id（字符串池正则，不依赖解析库）。

    ⚠️ 不能用 `.diag/touch_drawables.json`：它只收录 `Touch*` 前缀的互动区，
    而换装参数驱动的是 `cloth/stock/shose` 这类**部件名**，那里根本没有。
    moc3 的 id 表是明文，`ArtMesh\\d+`、`Cloth\\d*` 这些都能直接捞出来；
    顺序即 drawable 序号（与 coreModel 的 getDrawableOpacity 编号空间一致）。
    """
    out = []
    moc = os.path.join(P.OUT, 'Live2D', model_key, model_key + '.moc3')
    if not os.path.isfile(moc):
        return out
    try:
        raw = open(moc, 'rb').read()
    except Exception:
        return out
    seen = set()
    # ArtMesh + 语义部件名（Cloth/Stock/Shose/Shoe/Dress/Skirt/Sock/Siwa …）
    pat = re.compile(rb'(?:ArtMesh\d{0,4}|[A-Z][A-Za-z0-9_]{3,24})')
    for m in pat.finditer(raw):
        s = m.group().decode('ascii', 'ignore')
        # 过滤明显不是 id 的（全大写常量、太长）
        if not (4 <= len(s) <= 24):
            continue
        if s.isupper():
            continue
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def build():
    smap = json.load(open(MAP_PATH, encoding='utf-8'))
    costume = {}
    if os.path.isfile(COSTUME_PATH):
        costume = json.load(open(COSTUME_PATH, encoding='utf-8'))

    result = {}
    stats = {'models': 0, 'params': 0, 'mapped': 0, 'skipped': 0}

    for key, rows in sorted(smap.items()):
        params = [e.get('param') for e in rows
                  if e['kind'] in ('circle', 'drag') and e.get('param')]
        params = sorted(set(params))
        if not params:
            continue
        stats['models'] += 1
        names = drawable_names(key)
        idx = {n: i for i, n in enumerate(names)}
        m = {}
        for p in params:
            stats['params'] += 1
            tk = tokens_for(p)
            hits = [idx[n] for n in names if any(t in n.lower() for t in tk)]
            if hits:
                m[p] = sorted(set(hits))
                stats['mapped'] += 1
            else:
                stats['skipped'] += 1
        if m:
            result[key] = m
    return result, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    if not os.path.isfile(MAP_PATH):
        sys.exit(f'缺 {MAP_PATH}：先跑 scripts/build_ship_l2d_map.py')

    data, stats = build()
    print('模型 %d / 参数 %d → 映射成功 %d，跳过 %d（找不到对应 drawable）'
          % (stats['models'], stats['params'], stats['mapped'], stats['skipped']))
    for k in sorted(data)[:8]:
        print('  %-20s %d 个参数: %s' % (k, len(data[k]),
                                         ', '.join(list(data[k])[:5])))
    if args.check:
        print('（--check，未写盘）')
        return 0
    if not data:
        sys.exit('没有任何映射产出 —— 检查 .diag/touch_drawables.json 是否存在')
    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print('\n产物: %s (%.1f KB)' % (DST, os.path.getsize(DST) / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())
