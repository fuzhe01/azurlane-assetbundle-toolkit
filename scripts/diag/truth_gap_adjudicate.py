#!/usr/bin/env python3
"""真源类「缺失少数模型」的真伪判定。

## 用户判据
> 「单独一个模型的问题**一定是真源端出问题了**。」

所以 `CubismLookParameter` 缺 1 个（`ailunsamuna_3`）**必须查清是提取漏还是资产真无**。

## 三类缺失必须分开判（这是本脚本的核心）

| 缺失规模 | 例子 | 判据 | 含义 |
|---|---|---|---|
| **缺 1~7 个** | `LookParameter` 缺1 / `MaskController` 缺5 / `PartColorsEditor` 缺7 | 需逐个查 | **异常**，可能是真源端缺陷 |
| 缺 108~109 个 | `ParameterStore` 缺108 | 看是否两代资产 | 正常，旧模型本来就没有 |
| 缺 155~252 个 | `DisplayInfo*` 缺155 | 同上 | 正常，新特性只有新模型有 |

## 判据（区分「提取漏」与「资产真无」，三条独立证据）
1. **源包层**：直接扫该模型 bundle 里有没有这个类（不经过我们的产物）
2. **moc3 层**：该类的**语义依赖**在 moc3 里是否存在
   （如 LookParameter 依赖 `ParamAngleX` 之类参数；若 moc3 里无这些参数 ⇒ 资产真无）
3. **同类兄弟**：该模型是否有**同功能**的其它类（如 `CubismLookController`）

三条都指向「资产真无」⇒ 闸门应放行这种模型（标为已知差异）。
任一条指向「应该有」⇒ 是提取脚本的 bug。

用法:
  py -3 scripts/diag/truth_gap_adjudicate.py
  py -3 scripts/diag/truth_gap_adjudicate.py --class CubismLookParameter
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# 待判定的三个「缺少数」类，以及它们各自依赖的 moc3 参数
CASES = [
    ('CubismLookParameter', ['ailunsamuna_3'],
     ['ParamAngleX', 'ParamAngleY', 'ParamBodyAngleX', 'ParamEyeBallX']),
    ('CubismMaskController', ['aimierbeierding_2', 'lafei_4', 'nengdai_2',
                              'shengluyisi_3', 'z23_hx'], []),
    ('CubismPartColorsEditor', ['banrenma_2', 'bisimai_2', 'bulaimodun_5',
                                'lisailiu_2', 'ouruola_4', 'xianghe_2', 'xuefeng_3'], []),
]
# 对照：正常模型
CONTROLS = ['ougen_8', 'aersasi_3', 'yilishabai_6']
# 大批缺失的类（预期正常，作对照）
BULK = ('CubismParameterStore', 'CubismDisplayInfoParameterName', 'CubismEyeBlinkController')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def scan_bundle(ship):
    """返回 {类名: 实例数}"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    root = l2d_root()
    bp = os.path.join(root, ship)
    if not os.path.isfile(bp):
        return None
    env = UnityPy.load(bp)
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    cnt = collections.Counter()
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cnt[scripts.get(o.read().m_Script.path_id, '?')] += 1
        except Exception:
            pass
    return counter_to_dict(cnt)


def counter_to_dict(c):
    return dict(c)


def moc3_params(ship):
    """从 output 的模型目录读 param 名列表（不解析 moc3 二进制，用产物里的参数表）。"""
    # 产物在 Output/Live2D/<ship>/ 下；参数名可从 l2d_runtime_meta 的 params 或 model3 取
    md = os.path.join(P.OUT, 'Live2D', ship)
    if not os.path.isdir(md):
        return None
    # model3.json 里有 Groups，但没有全参数列表；用 moc3 里的参数方式太贵
    # ⇒ 用产物 motion 曲线里出现过的参数名做近似（能覆盖绝大多数）
    names = set()
    mdir = os.path.join(md, 'motion')
    if os.path.isdir(mdir):
        for f in os.listdir(mdir)[:5]:
            if not f.endswith('.motion3.json'):
                continue
            try:
                j = json.load(open(os.path.join(mdir, f), encoding='utf-8'))
                for c in j.get('Curves', []):
                    t = c.get('Target')
                    if isinstance(t, str):
                        names.add(t)
            except Exception:
                pass
    return names or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--class', dest='fcls', default=None)
    a = ap.parse_args()

    print('=' * 78)
    print('真源类「缺少数模型」真伪判定')
    print('=' * 78)

    # ---------- 先看矩阵里各类的缺失规模 ----------
    mp = os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json')
    if os.path.exists(mp):
        with open(mp, encoding='utf-8') as f:
            mx = json.load(f)
        models = mx['models']
        cc = mx['class_counts']
        n = mx['model_count']
        print(f'\n【0】缺失规模分布（{n} 个模型）')
        sizes = []
        for c, k in cc.items():
            sizes.append((n - k, c))
        sizes.sort()
        tier = collections.Counter()
        for miss, c in sizes:
            if miss == 0:
                tier['0 全库'] += 1
            elif miss <= 10:
                tier['1~10 少数'] += 1
            elif miss <= 120:
                tier['11~120 两代资产'] += 1
            else:
                tier['>120 新特性'] += 1
        for k, v in tier.items():
            print(f'  {k}: {v} 个类')
        print('\n  ⇒ 只有「1~10 少数」这一档需要逐个判真伪：')
        for miss, c in sizes:
            if 0 < miss <= 10:
                print(f'    {c:<44} 缺 {miss}')

    # ---------- 逐案判定 ----------
    for cls, miss_models, deps in CASES:
        if a.fcls and a.fcls != cls:
            continue
        print('\n' + '=' * 78)
        print(f'【判定】{cls} —— 缺 {len(miss_models)} 个模型')
        for mk in miss_models:
            print(f'\n  ▌{mk}')
            r = scan_bundle(mk)
            if r is None:
                print('    ✗ 源包不存在')
                continue
            n_cls = r.get(cls, 0)
            print(f'    证据① 源包层：{cls} 实例 = {n_cls}')
            # 同功能兄弟类
            siblings = [c for c in r if c.startswith('CubismLook') or
                        (cls.startswith('CubismMask') and c.startswith('CubismMask')) or
                        (cls.startswith('CubismPartColors') and 'Colors' in c)]
            print(f'    证据③ 兄弟类：{siblings}')
            if deps:
                ps = moc3_params(mk)
                if ps is None:
                    print(f'    证据② moc3 参数：读不到（无产物）')
                else:
                    have = [d for d in deps if d in ps]
                    lack = [d for d in deps if d not in ps]
                    print(f'    证据② moc3 依赖参数：有 {have} / 无 {lack}')
            # 判定
            if n_cls == 0:
                if deps and ps:
                    if len([d for d in deps if d in ps]) == 0:
                        verdict = '资产真无（连依赖参数都没有）⇒ 闸门应放行'
                    else:
                        verdict = '⚠️ 依赖参数在，但组件不在 ⇒ 需人工确认（可能提取漏或该模型不用跟随）'
                else:
                    verdict = '资产真无组件（无依赖可佐证，按源包为准）⇒ 闸门应放行'
            else:
                verdict = f'⚠️ 源包里有 {n_cls} 个，但产物为空 ⇒ **提取脚本 bug**'
            print(f'    ⇒ {verdict}')

    # ---------- 对照：正常模型 ----------
    print('\n' + '=' * 78)
    print('【阳性对照】正常模型应能读到这些类')
    for mk in CONTROLS:
        r = scan_bundle(mk)
        if r is None:
            print(f'  {mk}: 源包不存在')
            continue
        vals = [r.get(c, 0) for c, _, _ in CASES]
        print(f'  {mk:<16} Look={vals[0]} Mask={vals[1]} Colors={vals[2]}')

    # ---------- 对照：大批缺失的类（应正常）----------
    print('\n' + '=' * 78)
    print('【阴性对照】大批缺失的类（预期是「两代资产」，不是缺陷）')
    if os.path.exists(mp):
        with open(mp, encoding='utf-8') as f:
            mx = json.load(f)
        for c in BULK:
            k = mx['class_counts'].get(c, 0)
            print(f'  {c:<44} 覆盖 {k}/{mx["model_count"]} ⇒ 缺 {mx["model_count"]-k}（两代资产差异）')

    return 0


if __name__ == '__main__':
    sys.exit(main())
