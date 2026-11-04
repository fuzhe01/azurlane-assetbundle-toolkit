#!/usr/bin/env python3
"""用 `ship_l2d_id` 外键判定：`ship_l2d` 到底该覆盖多少模型。

## 上一版的方法缺陷（必须记）

`coverage_root_cause.py` 用「`l2d_animations` 非空」当「有 Live2D 互动」的判据，
得出 228 个。但 `l2d_animations` 是**动作名清单**，与 `ship_l2d`（互动区表）不是一回事 ——
我拿一个近似字段当了外键。

## 真正的外键

`ship_skin_template` 里有个字段叫 **`ship_l2d_id`** —— 名字本身就说明：
**该皮肤行指向 `ship_l2d` 表的哪一行（主键 `id`）**。

⇒ 正确判据：
```
游戏需要 ship_l2d 配置的模型 = { painting | skin 行里 ship_l2d_id 非空 }
ship_l2d.json 实际覆盖       = { painting | 该 painting 的 ship_l2d_id 在 ship_l2d 里查得到 }
差额 = 游戏要但没有配置的（= 真缺口）
```

## 三种结局
- 差额 ≈ 0 ⇒ 社区表其实覆盖够了，我的 106/264 口径算错
- 差额很大 ⇒ **H1 确认：社区快照漏了这些行**，需要从游戏侧重取
- `ship_l2d_id` 全空 ⇒ 该字段不承载此语义，需换判据

用法:
  py -3 scripts/diag/coverage_via_foreignkey.py
"""
import json
import os
import collections
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def main():
    A = os.path.join(P.ROOT, 'inputs', 'azdata')
    with open(os.path.join(A, 'azdata_ship_skin_template.json'), encoding='utf-8') as f:
        skin_local = json.load(f)          # 本机解出的权威版本
    with open(os.path.join(A, 'ship_l2d.json'), encoding='utf-8') as f:
        l2d = json.load(f)
    try:
        with open(os.path.join(A, 'ship_skin_template.json'), encoding='utf-8') as f:
            skin_comm = json.load(f)       # 社区版本（用于对照差异）
    except Exception:
        skin_comm = {}

    print('=' * 92)
    print('用 ship_l2d_id 外键判定覆盖率')
    print('=' * 92)

    # ---------- 1. 字段存在性 ----------
    sample = next(iter(skin_local.values()))
    print(f'\n【1】ship_l2d_id 字段存在: {"ship_l2d_id" in sample}')
    vals = [v.get('ship_l2d_id') for v in skin_local.values() if isinstance(v, dict)]
    print(f'  原始取值样例: {[repr(x) for x in vals[:8]]}')

    def norm(x):
        """ship_l2d_id 实测是 **list**（也可能是 int/str/逗号列表）；统一成 int 集合。"""
        out = set()
        if x in (None, '', 0, '0'):
            return out
        if isinstance(x, (list, tuple)):
            for y in x:
                out |= norm(y)
            return out
        if isinstance(x, int):
            return {x} if x else set()
        s = str(x).strip()
        if not s or s == '0':
            return out
        for part in s.split(','):
            part = part.strip()
            if not part:
                continue
            try:
                out.add(int(part))
            except ValueError:
                pass
        return out

    nonempty = [v for v in vals if norm(v)]
    print(f'  非空数量: {len(nonempty)} / {len(vals)}')
    sizes = collections.Counter(len(norm(v)) for v in vals)
    print(f'  每个行含 ship_l2d_id 个数分布: {dict(sizes)}')

    # ---------- 2. l2d 表主键集合 ----------
    l2d_ids = set()
    for k, v in l2d.items():
        if isinstance(v, dict) and v.get('id') is not None:
            l2d_ids.add(v.get('id'))
        else:
            try:
                l2d_ids.add(int(k))
            except (TypeError, ValueError):
                pass
    print(f'\n【2】ship_l2d 表主键数: {len(l2d_ids)}')

    # ---------- 3. 游戏要求集合（本机权威）----------
    need = collections.defaultdict(set)      # painting -> {ship_l2d_id}
    for v in skin_local.values():
        if not isinstance(v, dict):
            continue
        p = v.get('painting') or ''
        if not p:
            continue
        got = norm(v.get('ship_l2d_id'))
        if got:
            need[p] |= got
    print(f'\n【3】游戏要求（本机 skin_template 里 painting 有 ship_l2d_id）: {len(need)} 个模型')

    # ---------- 4. 实际能查到 ----------
    found = {p for p, ids in need.items() if ids & l2d_ids}
    missing = {p: ids for p, ids in need.items() if not (ids & l2d_ids)}
    print(f'  其中 ship_l2d 表里查得到: {len(found)}')
    print(f'  ★ 查不到的（真缺口）: {len(missing)}')
    if missing:
        items = sorted(missing.items())
        for p, ids in items[:20]:
            print(f'    {p}: 需要 ship_l2d_id={sorted(ids)}')

    # ---------- 5. 与资产对照 ----------
    root = P.archive_root()
    models = set()
    if root:
        d = os.path.join(root, 'files', 'AssetBundles', 'live2d')
        if os.path.isdir(d):
            models = set(os.listdir(d))
    if models:
        print(f'\n【4】与实际资产（{len(models)} 个模型）对照')
        print(f'  游戏要求 ∩ 资产: {len(set(need) & models)}')
        print(f'  游戏要求但资产不存在: {len(set(need) - models)}')
        only_asset = models - set(need)
        print(f'  有资产但游戏没要求（无 ship_l2d_id）: {len(only_asset)}')
        print(f'    例: {sorted(only_asset)[:10]}')

        # 关键比：缺口里有多少是真有资产的
        miss_with_asset = set(missing) & models
        print(f'\n  ★★ 真缺口且资产存在（= 游戏要互动但我们无配置）: {len(miss_with_asset)}')
        print(f'    这是一个**可补齐**的数字。例: {sorted(miss_with_asset)[:12]}')

    # ---------- 6. 结论 ----------
    print('\n' + '=' * 92)
    print('【结论】')
    if not nonempty:
        print('  ship_l2d_id 全空 ⇒ 该字段不承载此语义，换判据')
    elif models:
        gap = len(set(missing) & models)
        print(f'  游戏要求 {len(set(need) & models)} 个模型有互动配置；我们缺 {gap} 个')
        print(f'  ⇒ {"H1 确认：社区快照漏行，需从游戏侧重取" if gap > 5 else "覆盖基本够，缺口小"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
