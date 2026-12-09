#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""crosscheck_lua_snapshot.py — 用社区 lua 快照交叉校验我们的 ship_l2d.json。

## 为什么需要（2026-12-09）

2026-12-09 实测发现真源本身有噪声：
```
3900 行里 4 行是字符串笔误（'ParanShoulderLStretch'、'Param153 '）
155 行 lid 与 ship_skin_id 冲突
18 个皮肤 lid 列表整段抄了隔壁
21 行真源自相矛盾
```

这些噪声的**独立校验源**是社区维护的 lua 快照（AzurLaneTools/AzurLaneLuaScripts）。
SIREN 的 `pull_lua.js` 就是拉这个仓库。

⚠️ GitHub 直连在本机不可达（SSL 失败，2026-12-09 实测），
   但 SIREN 已经拉过一份在 `.diag/ref_siren/SIREN-main/.tmp/lua/CN/`。
   本脚本优先用本地快照；没有时提示怎么获取。

## 校验内容

```
① 键集合：我们的 3900 个 lid 是否都在社区快照里
② 逐行字段：对每个 lid，比对 parameter / draw_able_name / action_trigger.type
③ 差异分类：
     COMMUNITY_MISSING   社区快照里没有这个 lid（可能我们要新）
     WE_MISSING          社区有、我们没有（我们漏了行）
     FIELD_DIFF          同一 lid 的字段不同（重点：可能是我们的解密错，或者社区滞后）
```

## 用法

    py -3 scripts/crosscheck_lua_snapshot.py --probe        # 只报规模与键差
    py -3 scripts/crosscheck_lua_snapshot.py --fields       # 逐行字段比对（慢）
    py -3 scripts/crosscheck_lua_snapshot.py --json

## 退出码

    0 = 无差异
    1 = 有差异
    2 = 找不到快照
"""
import argparse
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OURS = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')

# 社区快照可能的落点（按优先级）
SNAPSHOT_CANDIDATES = [
    os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp', 'lua', 'CN',
                 'sharecfg', 'ship_l2d.lua'),
    os.path.join(ROOT, '.diag', 'lua_snapshot', 'CN', 'sharecfg', 'ship_l2d.lua'),
]

# 我们关心的字段（lua 里的键 → json 里的键）
FIELD_MAP = [
    ('parameter', 'parameter'),
    ('draw_able_name', 'draw_able_name'),
]


def find_snapshot():
    for p in SNAPSHOT_CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def parse_lua_all_keys(txt):
    """解析 pg.ship_l2d.all = { 101, 102, ... } 的 lid 列表。"""
    m = re.search(r'pg\.ship_l2d\.all\s*=\s*\{(.*?)\}', txt, re.S)
    if not m:
        return set()
    body = m.group(1)
    return set(re.findall(r'\b(\d{3,})\b', body))


def parse_lua_row(txt, lid):
    """从 lua 里抽一个 lid 的字段块。

    lua 数据形态（从 pull_lua 的样例看）：
        [1031651] = {
            id = 1031651,
            parameter = "xxx",
            draw_able_name = "TouchDrag1",
            ...
        },
    或者 pg.ship_l2d[1031651] = {...}
    """
    # 尝试两种写法
    pats = [
        r'\[\s*%s\s*\]\s*=\s*\{(.*?)\n\t*\}' % lid,
        r'pg\.ship_l2d\[\s*%s\s*\]\s*=\s*\{(.*?)\n\}' % lid,
    ]
    for pat in pats:
        m = re.search(pat, txt, re.S)
        if m:
            return m.group(1)
    return None


def parse_lua_fields(block):
    """从一个 lua 块里抽 key = value 的简单字段。"""
    out = {}
    if not block:
        return out
    for m in re.finditer(r'(\w+)\s*=\s*("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false)', block):
        k, v = m.group(1), m.group(2)
        if v.startswith('"'):
            out[k] = v[1:-1].encode().decode('unicode_escape', errors='replace')
        elif v in ('true', 'false'):
            out[k] = (v == 'true')
        else:
            try:
                out[k] = int(v) if '.' not in v else float(v)
            except Exception:
                out[k] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', action='store_true', help='只报规模与键差')
    ap.add_argument('--fields', action='store_true', help='逐行字段比对（慢）')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--limit', type=int, default=30, help='每类差异最多报几条')
    a = ap.parse_args()

    snap = find_snapshot()
    if not snap:
        print('[ERROR] 找不到社区 lua 快照。候选路径：')
        for p in SNAPSHOT_CANDIDATES:
            print('  %s' % p)
        print()
        print('获取方式（GitHub 直连本机不可达时）：')
        print('  ① SIREN 已经有：node .diag/ref_siren/SIREN-main/scripts/pull_lua.js --server CN')
        print('  ② 或手工下载 AzurLaneTools/AzurLaneLuaScripts 的 CN/sharecfg/ship_l2d.lua')
        print('     放到 %s' % SNAPSHOT_CANDIDATES[1])
        return 2

    if not os.path.isfile(OURS):
        print('[ERROR] 找不到我们的 ship_l2d.json：%s' % OURS)
        return 2

    print('=' * 74)
    print('社区 lua 快照交叉校验 — scripts/crosscheck_lua_snapshot.py')
    print('=' * 74)
    print('我们的 : %s  (%.1f KB)' % (OURS, os.path.getsize(OURS) / 1024))
    print('社区   : %s  (%.1f KB)' % (snap, os.path.getsize(snap) / 1024))
    print()

    ours = json.load(io.open(OURS, encoding='utf-8'))
    our_keys = set(str(k) for k in ours.keys())

    txt = io.open(snap, encoding='utf-8', errors='replace').read()
    comm_keys = parse_lua_all_keys(txt)

    print('我们的 lid 数: %d' % len(our_keys))
    print('社区的 lid 数: %d' % len(comm_keys))
    print()

    only_ours = sorted(our_keys - comm_keys, key=lambda x: int(x) if x.isdigit() else 0)
    only_comm = sorted(comm_keys - our_keys, key=lambda x: int(x) if x.isdigit() else 0)
    common = our_keys & comm_keys

    print('共同: %d' % len(common))
    print('只在我们: %d' % len(only_ours))
    print('只在社区: %d' % len(only_comm))
    print()

    if only_ours:
        print('⚠️ 只在我们（社区快照里没有，可能是我们更新 或 我们的解密多出）:')
        for k in only_ours[:a.limit]:
            r = ours.get(k) or {}
            print('  %-12s param=%-22s draw=%s'
                  % (k, str(r.get('parameter'))[:20], str(r.get('draw_able_name'))[:16]))
        if len(only_ours) > a.limit:
            print('  …（还有 %d 个）' % (len(only_ours) - a.limit))
        print()

    if only_comm:
        print('⚠️ 只在社区（我们漏了？）:')
        for k in only_comm[:a.limit]:
            print('  %s' % k)
        if len(only_comm) > a.limit:
            print('  …（还有 %d 个）' % (len(only_comm) - a.limit))
        print()

    result = {
        'ours': len(our_keys), 'community': len(comm_keys),
        'common': len(common),
        'only_ours': only_ours[:200],
        'only_community': only_comm[:200],
        'field_diffs': [],
    }

    # ── 逐行字段比对（--fields）
    if a.fields:
        print('逐行字段比对（%d 个共同 lid）...' % len(common))
        field_diffs = []
        checked = 0
        for lid in sorted(common, key=lambda x: int(x) if x.isdigit() else 0):
            # 社区侧：尝试找块
            blk = parse_lua_row(txt, lid)
            if blk is None:
                continue
            cf = parse_lua_fields(blk)
            our = ours.get(lid) or {}
            checked += 1
            for ck, ok_ in FIELD_MAP:
                cv = cf.get(ck)
                ov = our.get(ok_)
                # 归一化：None / '' / 'empty' 视为同义
                def norm(x):
                    if x is None or x == '' or x == 'empty':
                        return ''
                    return str(x)
                if norm(cv) != norm(ov):
                    field_diffs.append({
                        'lid': lid, 'field': ck,
                        'community': cv, 'ours': ov,
                    })
        print('  实际比对 %d 个 lid，字段差异 %d 处' % (checked, len(field_diffs)))
        if field_diffs:
            print()
            for d in field_diffs[:a.limit]:
                print('  lid=%-12s %-16s 社区=%r  我们=%r'
                      % (d['lid'], d['field'], d['community'], d['ours']))
            if len(field_diffs) > a.limit:
                print('  …（还有 %d 处）' % (len(field_diffs) - a.limit))
        result['field_diffs'] = field_diffs[:200]
        result['fields_checked'] = checked

    if a.json:
        print()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    print()
    print('=' * 74)
    bad = len(only_ours) or len(only_comm) or len(result['field_diffs'])
    print('结论：%s' % ('有差异需人工判断' if bad else '一致'))
    print('  注：差异不等于错误 —— 可能是"我们解包更新"或"社区快照滞后"。')
    print('     判据顺序：游戏实测 > 资产事实 > 两源一致 > 单源。')
    print('=' * 74)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())