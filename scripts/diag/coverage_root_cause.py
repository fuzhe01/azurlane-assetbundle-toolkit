#!/usr/bin/env python3
"""⚠️ 判据已作废（保留作反面教材，勿引用其结论）。

## 本脚本用错了判据

它拿 `l2d_animations` 非空当「有 Live2D 互动」，得出 228 个模型 ——
但 `l2d_animations` 是**动作清单**，与 `ship_l2d`（互动区表）不是一回事。

**正确外键是 `ship_skin_template.ship_l2d_id`**，见：
  · `coverage_via_foreignkey.py`（首次用对外键）
  · `coverage_final.py`（定稿口径，产出 A/B/C/D 分类）
  · `docs/SHIP_L2D_COVERAGE_2026-11-04.md`（结论：覆盖率 83.5%，真缺口 22）

---

原始说明（判据有误）：查清 `ship_l2d.json` 只覆盖 106/264 的根因（是快照不全，还是游戏本来如此）。

## 已有事实
```
inputs/azdata/ship_l2d.json        2505 行 / 113 个 ship_skin_id
  → 经 painting 映射到 111 个 unique 模型名，其中 106 个有实际资产
实际 live2d 模型                   264 个
  ⇒ 覆盖率 106/264 = 40.2%，158 个模型无配置

sharecfgdata/（本机从游戏包解出的配置目录）里 **没有 ship_l2d**
  ⇒ 这个表不是本机解包所得，只能来自社区快照
azdata_version.json 的 files 列表只有 3 个（skin_template / statistics / template）
  ⇒ 台账里根本没有登记 ship_l2d，来源不明
```

## 本脚本要回答的问题（三种可能，处置完全不同）

| 假设 | 判据 | 含义 |
|---|---|---|
| **H1 社区快照不全** | `ship_l2d` 覆盖的模型 ↔ 全库模型的**舰船分组**是否有系统性缺口 | 能补 |
| **H2 游戏本来只给部分模型配** | 无配置的模型在 `ship_skin_template` 里是否有某种共同特征（如 `l2d_*` 字段为空） | 补不了，属设计 |
| **H3 版本错位** | `ship_l2d` 的版本 vs 本机资产版本 | 需重新取 |

## 判据设计（关键：用**游戏包里的**数据交叉验证，不用社区数据自证）
`sharecfgdata/ship_skin_template` 是本机解出来的真数据，里面有 `l2d_*` 系列字段：
  `l2d_animations` / `l2d_drag_rate` / `l2d_ignore_drag` / `l2d_para_range` / `l2d_se` / `l2d_voice_calibrate`
**若某模型的 skin 行里 `l2d_animations` 非空 ⇒ 游戏确实给它配了 Live2D 互动**

⇒ 拿「有 l2d_animations 的皮肤」的数量与 106 比：
   · 数量接近 ⇒ H2 成立（游戏本来只给这些配）
   · 数量远大于 106 ⇒ H1 成立（社区快照漏了）

用法:
  py -3 scripts/diag/coverage_root_cause.py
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

    with open(os.path.join(A, 'ship_l2d.json'), encoding='utf-8') as f:
        l2d = json.load(f)
    with open(os.path.join(A, 'ship_skin_template.json'), encoding='utf-8') as f:
        skin = json.load(f)
    with open(os.path.join(A, 'azdata_ship_skin_template.json'), encoding='utf-8') as f:
        skin_local = json.load(f)

    print('=' * 92)
    print('ship_l2d 覆盖率根因分析')
    print('=' * 92)

    # ---------- 1. 数据来源核对 ----------
    print('\n【1】数据来源')
    print(f'  ship_l2d.json: {len(l2d)} 行（社区快照，本机 sharecfgdata 里**没有**这张表）')
    print(f'  ship_skin_template.json（社区）: {len(skin)} 行')
    print(f'  azdata_ship_skin_template.json（**本机解出**）: {len(skin_local)} 行')

    # ---------- 2. ship_l2d 覆盖 + 真源字段 ----------
    id2paint = {}
    paint2row = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        try:
            sid = int(k)
        except (TypeError, ValueError):
            continue
        p = v.get('painting') or ''
        if p:
            id2paint[sid] = p
            paint2row[p] = v

    cov = set()
    for row in l2d.values():
        if not isinstance(row, dict):
            continue
        key = id2paint.get(row.get('ship_skin_id'))
        if key:
            cov.add(key)
    print(f'\n【2】ship_l2d 覆盖 {len(cov)} 个 unique 模型名')

    root = None
    try:
        root = P.archive_root()
    except Exception:
        pass
    models = set()
    if root:
        d = os.path.join(root, 'files', 'AssetBundles', 'live2d')
        if os.path.isdir(d):
            models = set(os.listdir(d))
    print(f'  实际 live2d 资产模型: {len(models)}')
    inter = cov & models
    print(f'  覆盖且有资产: {len(inter)}  未覆盖: {len(models - cov)}')

    # ---------- 3. ★ 关键：用游戏包真数据判 H1 vs H2 ----------
    print('\n【3】★ 用 sharecfgdata（本机解出）判「游戏给谁配了 Live2D 互动」')
    # 找 l2d 相关字段
    sample = next(iter(skin_local.values()))
    l2d_fields = [k for k in sample if 'l2d' in k.lower()]
    print(f'  skin_template 里的 l2d 字段: {l2d_fields}')

    # 统计哪些 painting 的 l2d_animations 非空
    has_anim, no_anim = set(), set()
    for k, v in skin_local.items():
        if not isinstance(v, dict):
            continue
        p = v.get('painting') or ''
        if not p:
            continue
        if v.get('l2d_animations'):
            has_anim.add(p)
        else:
            no_anim.add(p)
    print(f'  l2d_animations 非空的 painting: {len(has_anim)}')
    print(f'  l2d_animations 为空的 painting: {len(no_anim)}')

    if models:
        ah = has_anim & models
        print(f'  其中在资产里的: {len(ah)}')
        print(f'  有动画但与 ship_l2d 覆盖的交集: {len(ah & cov)}')
        print(f'  有动画但 ship_l2d 没覆盖的: {len(ah - cov)}')
        if ah - cov:
            print(f'    ★ 这些是「游戏配了动画但社区表漏了」的候选：')
            print(f'      {sorted(ah - cov)[:15]}')

    # ---------- 4. 覆盖到的模型 vs 未覆盖模型，看它们的 skin 行差异 ----------
    print('\n【4】覆盖 vs 未覆盖模型的 skin 行特征对比')
    def feats(p):
        r = paint2row.get(p) or {}
        return {
            'l2d_animations': bool(r.get('l2d_animations')),
            'l2d_para_range': bool(r.get('l2d_para_range')),
            'l2d_drag_rate': bool(r.get('l2d_drag_rate')),
            'l2d_se': bool(r.get('l2d_se')),
        }
    a1 = [feats(p) for p in (cov & models)]
    a2 = [feats(p) for p in (models - cov)]
    for label, arr in (('已覆盖', a1), ('未覆盖', a2)):
        if not arr:
            print(f'  {label}: 空')
            continue
        c = collections.Counter()
        for x in arr:
            for k, v in x.items():
                c[f'{k}={v}'] += 1
        print(f'  {label}（{len(arr)} 个）: {dict(c)}')

    # ---------- 5. 结论 ----------
    print('\n' + '=' * 92)
    print('【结论口径】')
    if models:
        n_really = len(has_anim & models)
        print(f'  游戏包说：{n_really} 个模型有 l2d_animations')
        print(f'  社区表说：{len(inter)} 个模型有互动配置')
        if n_really > len(inter) + 10:
            print('  ⇒ H1 快照不全（游戏配得更多，社区表漏了）')
        elif abs(n_really - len(inter)) <= 10:
            print('  ⇒ H2 游戏本来只给这些配（数量吻合）')
        else:
            print('  ⇒ 数字关系反常，需人工看字段语义')
    return 0


if __name__ == '__main__':
    sys.exit(main())
