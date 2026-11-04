#!/usr/bin/env python3
"""真源类矩阵 → 产物差集：哪类真源已落、哪类没落（三档判定）。

> 这是「直接落实真源」的主入口。**新会话接手 Live2D 问题，先跑这个。**

## 为什么不用逐个破译

过去一个月 30+ 个 bug 全是「用户报 → 挖根因 → 修 → 再报」。
根因不是不耐心，是**不知道真源里有什么**——只有出事才去找。

本脚本反过来：先把「源包组件类 × 模型」扫成表（`truth_class_matrix.py`），
再与「产物落了什么」做差集 ⇒ **任何遗漏自动暴露，不用等 bug**。

## 前置
```powershell
py -3 scripts/diag/truth_class_matrix.py     # 生成 .diag/truth_class_matrix.json
py -3 scripts/diag/truth_missing_dump3.py    # 未提取类「是否真有载荷」判定
py -3 scripts/diag/truth_product_diff.py     # 本脚本：出总表
```

## 三档判定（每类必须落到某一档，不允许「不知道」）

| 档 | 判据 | 处置 |
|---|---|---|
| `DONE` | 产物里有对应字段且非空（已核对） | 无动作 |
| `HAS_DATA` | 有载荷，**可直接提取** | ★ 真工作 |
| `PTR_ONLY` | 载荷 PPtr 指向外部 ⇒ 查指向 | ★ 追 PPtr |
| `CONSTANT` | 有实例但无载荷/全默认 | 无需提取 |
| `GAP_ASSET` | PPtr 空引用 ⇒ **资产里就没有** | 记缺口，闸门放行 |
| `BULK_DIFF` | 只有部分模型有（两代资产） | 按需 |

判定依据来自 `truth_missing_dump3.py`（三对照通过）与 `truth_pptr_resolve.py`。
"""
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

MX = os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json')
V3 = os.path.join(P.ROOT, '.diag', 'truth_missing_verdict3.json')
PTR = os.path.join(P.ROOT, '.diag', 'truth_pptr_resolve.json')
META = os.path.join(P.OUT, 'gallery_v2', 'l2d_runtime_meta.json')

# 已确认落在产物里的类（字段名 → 核对方式）
DONE_MAP = {
    'Live2dChar': 'char',
    'CubismLookParameter': 'look',
    'CubismDisplayInfoParameterName': 'params',
    'CubismDisplayInfoPartName': 'parts',
    'CubismRaycastable': None,      # → model3 HitAreas（不在 meta 里）
    'CubismMoc': None,              # → moc3 二进制
    'CubismPhysicsController': None,  # → physics3
    'CubismModel': None,
    'CubismParameter': None,        # 容器类，值由 moc3 承载
    'CubismPart': None,
    'CubismDrawable': None,
    'CubismRenderer': 'RUNTIME_ONLY',
    'CubismRenderController': 'RUNTIME_ONLY',
    'CubismRaycaster': 'RUNTIME_ONLY',
    'CubismPartsInspector': 'RUNTIME_ONLY',
    'CubismParametersInspector': 'RUNTIME_ONLY',
    'CubismCriSrcMouthInput': 'CONST_APPLIED',   # 常量已写死在前端
    'CubismMouthController': 'CONST_APPLIED',
    'CubismPartColorsEditor': 'CONSTANT',
}


def main():
    for need, path in (('矩阵', MX), ('v3 判定', V3)):
        if not os.path.exists(path):
            print(f'✗ 缺 {need}: {path}')
            print('  先跑 truth_class_matrix.py / truth_missing_dump3.py')
            return 2

    with open(MX, encoding='utf-8') as f:
        mx = json.load(f)
    with open(V3, encoding='utf-8') as f:
        v3 = json.load(f)
    ptr = {}
    if os.path.exists(PTR):
        with open(PTR, encoding='utf-8') as f:
            ptr = json.load(f)

    n = mx['model_count']
    cc = mx['class_counts']
    totals = mx['class_totals']

    # meta 用于核对 DONE
    meta = {}
    if os.path.exists(META):
        with open(META, encoding='utf-8') as f:
            meta = json.load(f)

    print('=' * 96)
    print(f'真源 → 产物 差集总表（{n} 模型 / {len(cc)} 组件类）')
    print('=' * 96)
    print(f'{"类名":<44}{"覆盖":>6}{"实例":>8}  {"档":<12}说明')
    print('-' * 118)

    rows = []
    for cls, k in sorted(cc.items(), key=lambda t: (-t[1], t[0])):
        # 决定档位：优先 DONE_MAP，其次 v3，其次 PTR 空引用
        tier, why = None, ''
        if cls in DONE_MAP:
            v = DONE_MAP[cls]
            if v is None:
                tier, why = 'DONE', '已落在产物（非 meta 载体）'
            elif v in ('RUNTIME_ONLY', 'CONSTANT'):
                tier, why = v, '字段全是运行时/默认值'
            elif v == 'CONST_APPLIED':
                tier, why = 'DONE', '常量已写死在前端'
            else:
                # 核对 meta 里是否真的非空
                filled = sum(1 for x in meta.values()
                             if isinstance(x.get(v), (list, dict)) and len(x[v]) > 0)
                if filled:
                    tier, why = 'DONE', f'产物 {v} 非空 {filled}/{len(meta)}'
                else:
                    tier, why = 'MISSING', f'⚠️ 标 {v} 但产物为空'
        elif cls in v3:
            verdict = v3[cls]
            if verdict == 'PTR_ONLY':
                info = ptr.get(cls) or {}
                vd = info.get('verdict', '')
                if 'EMPTY_REF' in vd:
                    tier, why = 'GAP_ASSET', 'PPtr 空引用 ⇒ 资产里没有载荷'
                elif '外部文件' in vd:
                    tier, why = 'PTR_EXTERNAL', 'PPtr 指向外部文件 ⇒ 需额外资产包'
                else:
                    tier, why = 'PTR_ONLY', 'PPtr 未解析'
            elif verdict == 'HAS_DATA':
                tier, why = 'HAS_DATA', '★ 有载荷可直接提取'
            elif verdict == 'CONSTANT':
                tier, why = 'CONSTANT', '无载荷/全默认'
            else:
                tier, why = verdict, ''
        else:
            tier, why = '?UNKNOWN', '未判定（需跑 truth_missing_dump3）'

        rows.append((cls, k, totals.get(cls, 0), tier, why))
        print(f'{cls:<44}{k:>6}{totals.get(cls,0):>8}  {tier:<12}{why}')

    print('\n' + '=' * 96)
    print('按档汇总（★ 为真工作）')
    import collections
    tiers = collections.defaultdict(list)
    for cls, k, tot, tier, why in rows:
        tiers[tier].append(cls)
    shown = [('DONE', '已落实'), ('HAS_DATA', '★ 可提取载荷'),
             ('PTR_ONLY', '★ PPtr 待解析'), ('PTR_EXTERNAL', '★ 需额外资产包'),
             ('GAP_ASSET', '资产无载荷 ⇒ 记缺口'),
             ('CONSTANT', '常量/默认 ⇒ 无需提取'),
             ('RUNTIME_ONLY', '运行时字段 ⇒ 资产无'), ('?UNKNOWN', '未判定')]
    for t, label in shown:
        if tiers.get(t):
            print(f'  {t:<14}{label:<24}{len(tiers[t]):>2} 个: {tiers[t]}')

    work = tiers.get('HAS_DATA', []) + tiers.get('PTR_ONLY', [])
    print('\n' + '=' * 96)
    if work:
        print(f'★ 真工作清单（{len(work)} 项）')
        for c in work:
            print(f'  {c}')
    else:
        print('★ 没有「可提取但未提取」的类 ⇒ 真源提取侧已完备')

    gap = tiers.get('GAP_ASSET', [])
    if gap:
        print(f'\n资产本身没有载荷的类（{len(gap)} 项，闸门应放行）')
        for c in gap:
            print(f'  {c}  ← {next(r[4] for r in rows if r[0]==c)}')

    print('\n' + '=' * 96)
    print('口径提醒：覆盖率数字必须用项目权威脚本（如 build_ship_l2d_map 的 painting 映射），')
    print('          不要自己现写映射——本轮曾把 106/264 算成 111/264。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
