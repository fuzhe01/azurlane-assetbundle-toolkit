#!/usr/bin/env python3
"""表情真源穷尽：`CubismExpressionData` 到底在不在源包里。

## 上一版 GAP_ASSET 结论的漏洞

我此前判 `CubismExpressionController` 为「资产无载荷」，理由是它的
`ExpressionsList` PPtr 是 `{m_FileID:0, m_PathID:0}` 空引用。

**漏洞**：我只看了**控制器自己**那个 PPtr，没查 `CubismExpressionData`
这个**数据类**本身有没有实例。md 证实它存在（typedef#14089，字段
`Type / FadeInTime / FadeOutTime / Parameters`）—— `Parameters` 就是表情定义本体。

⇒ 正确做法：直接扫源包里有没有 `CubismExpressionData` /
`CubismExpressionList` 的 MonoBehaviour 实例。

## 判据
- 有实例 ⇒ **可提取**，表情能真源还原
- 无实例 ⇒ 真的没有，需另找

用法:
  py -3 scripts/diag/expression_asset_hunt.py
  py -3 scripts/diag/expression_asset_hunt.py --all
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

TARGET_CLASSES = (
    'CubismExpressionController',
    'CubismExpressionList',
    'CubismExpressionData',
)


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def scan(bp):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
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
    samples = {}
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cn = scripts.get(o.read().m_Script.path_id, '')
        except Exception:
            continue
        if cn not in TARGET_CLASSES:
            continue
        cnt[cn] += 1
        if cn not in samples:
            try:
                samples[cn] = o.read_typetree()
            except Exception as e:
                samples[cn] = {'_err': repr(e)}
    return dict(cnt), samples


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--ship', action='append', default=None)
    a = ap.parse_args()

    root = l2d_root()
    models = sorted(os.listdir(root))
    if a.ship:
        models = a.ship
    elif not a.all:
        models = models[:6]

    print('=' * 88)
    print(f'表情真源穷尽（查 {len(models)} 个源包）')
    print('=' * 88)
    print(f'目标类: {TARGET_CLASSES}')

    agg = collections.Counter()
    any_data = []
    for i, mk in enumerate(models, 1):
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            continue
        try:
            cnt, samples = scan(bp)
        except Exception as e:
            print(f'  {mk}: ✗ {e}')
            continue
        for c in TARGET_CLASSES:
            agg[c] += cnt.get(c, 0)
        if cnt.get('CubismExpressionData', 0) or cnt.get('CubismExpressionList', 0):
            any_data.append((mk, cnt, samples))
            print(f'\n  ★ {mk}: {cnt}')
            for cn, tt in samples.items():
                print(f'      {cn}: {json.dumps(tt, ensure_ascii=False, default=str)[:400]}')
        if i % 20 == 0 or i == len(models):
            print(f'  [{i}/{len(models)}] 累计 {dict(agg)}')

    print('\n' + '=' * 88)
    print('汇总')
    for c in TARGET_CLASSES:
        print(f'  {c:<28} 实例 {agg.get(c,0)}')

    if any_data:
        print(f'\n★ 有 CubismExpressionData/List 的模型: {len(any_data)}')
        for mk, cnt, s in any_data[:10]:
            print(f'  {mk}: {cnt}')
        print('\n⇒ 检查样本里 CubismExpressionData 的 Parameters 字段是否非空')
        for mk, cnt, s in any_data[:5]:
            d = s.get('CubismExpressionData')
            if isinstance(d, dict):
                print(f'  {mk}: {json.dumps(d, ensure_ascii=False, default=str)[:300]}')
    else:
        print('\n⇒ **没有** CubismExpressionData / List 的实例')
        print('   ⇒ 表情定义本体确实不在源包里 ⇒ GAP_ASSET 结论成立')
        print('   ⇒ 但 `ship_skin_expression.json` 的「状态→编号」映射仍在手上，')
        print('     缺的是「编号→参数改动」这一层')
    return 0


if __name__ == '__main__':
    sys.exit(main())
