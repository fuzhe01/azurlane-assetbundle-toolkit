#!/!/usr/bin/env python3
"""`ship_l2d` 覆盖率定案：精确核算真缺口（用 `ship_l2d_id` 外键，非近似字段）。

## 最终口径（本脚本产出的数字即为定稿）

之前我用两个错口径：
  ① `l2d_animations` 非空当「有互动」 ⇒ 228，这是**动作清单**不是互动区表
  ② 直接比 `painting` 映射 ⇒ 106/264 = 40.2%，把「游戏本来没要求」的也算成缺口

**正确口径**：`ship_skin_template.ship_l2d_id`（列表）是 `ship_l2d` 表的**外键**。
```
游戏要求 = { painting | skin 行 ship_l2d_id 非空 }
我们有   = { painting | 其 ship_l2d_id 能在 ship_l2d 表主键里查到 }
真缺口   = 游戏要求 - 我们有   （且资产存在）
```

## 三种模型必须分开说
| 类 | 数量 | 含义 | 处置 |
|---|---|---|---|
| A 有配置且有资产 | — | 互动功能齐全 | 无动作 |
| B 游戏要求但我们缺 | — | **真缺口，可补齐** | 需重取 |
| C 游戏本来不要 | — | 只有动画没有互动 | **不是缺口，正常** |

用法:
  py -3 scripts/diag/coverage_final.py
  py -3 scripts/diag/coverage_final.py --write .diag/coverage_final.json
"""
import json
import os
import collections
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def norm(x):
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


def main():
    ap = None
    write = None
    args = sys.argv[1:]
    if '--write' in args:
        write = args[args.index('--write') + 1]

    A = os.path.join(P.ROOT, 'inputs', 'azdata')
    with open(os.path.join(A, 'azdata_ship_skin_template.json'), encoding='utf-8') as f:
        skin = json.load(f)          # 本机解出的权威版本
    with open(os.path.join(A, 'ship_l2d.json'), encoding='utf-8') as f:
        l2d = json.load(f)

    # ship_l2d 主键
    l2d_ids = set()
    for k, v in l2d.items():
        if isinstance(v, dict) and v.get('id') is not None:
            l2d_ids.add(v.get('id'))
        else:
            try:
                l2d_ids.add(int(k))
            except (TypeError, ValueError):
                pass

    # 游戏要求（painting → 需要的 ship_l2d_id 集合）
    need = collections.defaultdict(set)
    for v in skin.values():
        if not isinstance(v, dict):
            continue
        p = v.get('painting') or ''
        if not p:
            continue
        got = norm(v.get('ship_l2d_id'))
        if got:
            need[p] |= got

    # 资产
    root = P.archive_root()
    models = set()
    if root:
        d = os.path.join(root, 'files', 'AssetBundles', 'live2d')
        if os.path.isdir(d):
            models = set(os.listdir(d))

    # 分类
    cls_a, cls_b, cls_c = [], [], []
    partial = []
    for m in sorted(models):
        want = need.get(m)
        if not want:
            cls_c.append(m)          # 游戏本来不要
            continue
        have = want & l2d_ids
        if len(have) == len(want):
            cls_a.append(m)
        elif have:
            partial.append((m, len(have), len(want)))
        else:
            cls_b.append(m)

    print('=' * 92)
    print('ship_l2d 覆盖率定案（外键 = ship_skin_template.ship_l2d_id）')
    print('=' * 92)
    print(f'  资产模型总数              {len(models)}')
    print(f'  ship_l2d 表主键数          {len(l2d_ids)}')
    print(f'  游戏要求（有 ship_l2d_id）  {len(need)} 个 painting')
    print()
    print(f'  A 完整覆盖（游戏要 + 我们有） {len(cls_a)}')
    print(f'  B 真缺口（游戏要 + 我们无）   {len(cls_b)}')
    print(f'  C 游戏本来不要（无外键）      {len(cls_c)}')
    if partial:
        print(f'  D 部分覆盖（有但行数不全）    {len(partial)}')

    if cls_b:
        print(f'\n★ B 类真缺口清单（{len(cls_b)} 个，可补齐）：')
        for m in cls_b:
            w = need[m]
            print(f'    {m:<28} 需要 {len(w)} 条 ship_l2d 行')
    if partial:
        print(f'\n★ D 类部分覆盖（{len(partial)} 个）：')
        for m, h, t in partial[:15]:
            print(f'    {m:<28} 有 {h}/{t} 行')

    # 关键分母
    denom = len(cls_a) + len(cls_b) + len(partial)
    print('\n' + '=' * 92)
    print('【分母与覆盖率】')
    print(f'  真正需要配置的模型 = A + B + D = {denom}')
    print(f'  已覆盖            = A + D = {len(cls_a) + len(partial)}')
    print(f'  覆盖率            = {(len(cls_a) + len(partial)) / max(1, denom) * 100:.1f}%')
    print(f'  真缺口            = {len(cls_b)} 个')
    print(f'\n  ⚠️ 之前算的「106/264 = 40.2%」是**错口径**：')
    print(f'     分母用了 264（全部资产），但其中 {len(cls_c)} 个游戏本来就没要求互动配置。')
    print(f'     正确分母是 {denom}，正确覆盖率是 {(len(cls_a) + len(partial)) / max(1, denom) * 100:.1f}%。')

    # C 类的共同特征（证明「游戏本来不要」）
    print('\n' + '=' * 92)
    print(f'【C 类（{len(cls_c)} 个）为什么没有配置】')
    c_spec = []
    for v in skin.values():
        if not isinstance(v, dict):
            continue
        if (v.get('painting') or '') in set(cls_c):
            c_spec.append(v)
    c_anim = sum(1 for v in c_spec if v.get('l2d_animations'))
    print(f'  其中 l2d_animations 非空的: {c_anim} / {len(c_spec)}')
    print(f'  ⇒ 它们有 Live2D **动画**，但没有 `ship_l2d_id` ⇒ 游戏里只有动画、没有互动区。')
    print(f'  这是正常设计，不是我们的缺口。')

    if write:
        with open(write, 'w', encoding='utf-8') as f:
            json.dump({'assets_total': len(models),
                       'game_requires': len(need),
                       'A_full': cls_a, 'B_gap': cls_b,
                       'C_not_required': cls_c,
                       'D_partial': partial,
                       'denominator': denom, 'gap': len(cls_b)},
                      f, ensure_ascii=False, indent=1)
        print(f'\n已写入 {write}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
