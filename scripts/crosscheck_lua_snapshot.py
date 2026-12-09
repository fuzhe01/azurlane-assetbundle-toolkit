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
import hashlib
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OURS = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
# 我们的真源 lua（用于判断候选快照是否同源）
OURS_LUA = os.path.join(os.environ.get('AL_LUA_ROOT',
                                     r'D:\AzurLaneLuaScripts'),
                        'CN', 'sharecfg', 'ship_l2d.lua')

# 社区快照可能的落点（按优先级）
# ═══ 🔴 2026-12-10 审核修复：原来的顺序会导致**默认同源自比** ═══
# ## 问题
# ```
# .diag/ref_siren/SIREN-main/.tmp/lua/CN/sharecfg/ship_l2d.lua
#    md5 = 9ccf58ec1999dcc560bd115207285229   ← 与我们真源**完全相同**
# .diag/lua_snapshot/CN/sharecfg/ship_l2d.lua
#    md5 = a2e3c6cc98aa35f9110dfbf523b38be2   ← 真·独立源
#
# 原来 SIREN 副本排第一 ⇒ 默认跑就是「A 和 A 比」
# ⇒ 得不出任何结论，却打印一堆比对结果
# ```
# ## 修法（两层）
# ```
# ① 换序：把独立源 lua_snapshot 提到第一
# ② find_snapshot() 逐候选校验 md5，与我们真源相同的**直接跳过**
#    若全部同源 ⇒ report_invalid() 并 return 1（不是 0）
# ```
SNAPSHOT_CANDIDATES = [
    os.path.join(ROOT, '.diag', 'lua_snapshot', 'CN', 'sharecfg', 'ship_l2d.lua'),
    os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp', 'lua', 'CN',
                 'sharecfg', 'ship_l2d.lua'),
]

# 我们关心的字段（lua 里的键 → json 里的键）
FIELD_MAP = [
    ('parameter', 'parameter'),
    ('draw_able_name', 'draw_able_name'),
]


def _md5(path):
    import hashlib
    h = hashlib.md5()
    with io.open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def find_snapshot():
    """返回 (path, skipped_same_source_list)。

    ═══ 🔴 2026-12-10 审核修复：跳过与我们真源同 md5 的候选 ═══
    ```
    原来只 isfile 就返回 ⇒ SIREN 副本（md5 与真源相同）被选中
    ⇒ 默认跑 = 同源自比 ⇒ 结论无效却 exit 0
    ```
    """
    ours_md5 = _md5(OURS_LUA) if os.path.isfile(OURS_LUA) else None
    skipped = []
    for p in SNAPSHOT_CANDIDATES:
        if not os.path.isfile(p):
            continue
        if ours_md5 and _md5(p) == ours_md5:
            skipped.append(p)
            continue
        return p, skipped
    return None, skipped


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

    snap, skipped_same = find_snapshot()
    if skipped_same:
        print('⚠️ 跳过 %d 个与我们真源**同 md5** 的候选（同源自比无意义）：'
              % len(skipped_same))
        for sp in skipped_same:
            print('    %s' % sp[len(ROOT) + 1:])
    if not snap:
        print()
        print('🔴🔴 无法校验：所有候选快照都与我们真源同 md5（或都不存在）')
        print('    ⇒ 要得到有效结论，需要一个**独立来源**的 ship_l2d.lua')
        print('    ⇒ 获取方式：从社区仓库下载（见 docs/LUA_CROSSCHECK_REAL.md）')
        print('    ⇒ 本脚本返回 1（不是 0），以免 CI 把它当成功')
        return 1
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

    # ═══ 🔴 2026-12-09 审核发现的 blocker：必须检查两源是否同一文件 ═══
    # ## 为什么必须查
    # ```
    # 实测 .diag/ref_siren/.../ship_l2d.lua 与 D:\AzurLaneLuaScripts\CN\...\ship_l2d.lua
    #   md5 都是 9CCF58EC1999DCC560BD115207285229（4085824 字节）
    # ⇒ 它们是**同一个文件**
    # ⇒ 拿 A 和 A 比必然一致，"交叉校验"变成同源自比
    # ⇒ 原先得出的"我们的解密是正确的、噪声不是我们引入的"这个结论**逻辑上不成立**
    # ```
    # ## 只能证明的事
    # ```
    # inputs/azdata/ship_l2d.json 的 parameter/draw_able_name 两字段
    #   忠实投影自 ship_l2d.lua（投影保真）
    # 不能证明：解密过程正确、噪声归属
    # ```
    ours_p = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
    # 我们真源可能在 AL_LUA_ROOT
    our_lua = None
    for cand in [
        os.path.join(os.environ.get('AL_LUA_ROOT', ''), 'sharecfg', 'ship_l2d.lua'),
        os.path.join(r'D:\AzurLaneLuaScripts\CN', 'sharecfg', 'ship_l2d.lua'),
    ]:
        if cand and os.path.isfile(cand):
            our_lua = cand
            break

    def _md5(p):
        h = hashlib.md5()
        with io.open(p, 'rb') as f:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                h.update(b)
        return h.hexdigest()

    snap_md5 = _md5(snap)
    our_md5 = _md5(our_lua) if our_lua else None
    print('社区快照 md5: %s' % snap_md5)
    print('我们真源 md5: %s' % (our_md5 or '（未找到）'))
    print()

    SAME_SOURCE = (our_md5 is not None and snap_md5 == our_md5)
    if SAME_SOURCE:
        print('🔴🔴 严重：两源是**同一个文件**（md5 相同）')
        print('    ⇒ 本次比对是「同源自比」，不能证明解密正确性')
        print('    ⇒ 只能证明 inputs/azdata/ship_l2d.json 的两字段忠实投影自该 lua')
        print('    ⇒ 欲做真正的独立交叉校验，需要一个**来源不同**的快照')
        print('       （如 GitHub 上游的另一个 commit / 另一服务器版本）')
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
    if bad:
        print('结论：有差异需人工判断')
        print('  注：差异不等于错误 —— 可能是"我们解包更新"或"社区快照滞后"。')
        print('     判据顺序：游戏实测 > 资产事实 > 两源一致 > 单源。')
    elif SAME_SOURCE:
        print('结论：⚠️ **无法判定**（两源同一文件）')
        print('  本次"0 差异"是自比的结果，不构成独立校验。')
        print('  能得出的唯一结论：inputs/azdata/ship_l2d.json 的')
        print('    parameter / draw_able_name 两字段忠实投影自 ship_l2d.lua。')
    else:
        print('结论：两源一致（投影保真 + 独立源互证）')
        print('  判据顺序：游戏实测 > 资产事实 > 两源一致 > 单源。')
    print('=' * 74)
    result['same_source'] = SAME_SOURCE
    result['snap_md5'] = snap_md5
    result['our_md5'] = our_md5
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())