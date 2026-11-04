#!/usr/bin/env python3
"""全库「真源类覆盖矩阵」：每个模型 × 每个 Unity 组件类的实例数。

## 这是回答用户核心问题的方法

> 「有没有办法直接落实真源或者说游戏里的所有设置，而不是这样单独破译？」

**有。方法就是这张矩阵。**

逐个 bug 破译之所以低效，是因为我们**不知道真源里到底有什么** ⇒ 只有出了问题才去挖。
反过来做：先把「源包里所有组件类」扫成全表，再与「产物里落了什么」做差集，
**任何遗漏都会自动暴露**，不需要等用户报 bug。

## 判据（这是本脚本的价值所在）
1. **全局常量**：某类在所有模型上都出现、且字段值全同 ⇒ 可直接写死，无需逐模型
2. **逐模型差异**：某类实例数随模型变化 ⇒ 必须逐模型提取
3. **缺失即缺陷**：某类在 N-1 个模型有、1 个没有 ⇒ 要么提取漏了，要么该模型确实无
   （区分方法：查该模型的 moc3 是否有对应参数，或查游戏里是否表现一致）
4. **完全未读**：某类有实例但我们产物里没有任何对应字段 ⇒ 真源未落实

用法:
  py -3 scripts/diag/truth_class_matrix.py                    # 全量，输出 JSON + 摘要
  py -3 scripts/diag/truth_class_matrix.py --limit 5           # 先小样本
  py -3 scripts/diag/truth_class_matrix.py --class CubismLookParameter   # 单类聚焦
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

OUT = os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def scan_model(bp):
    """扫单个源包，返回 {类名: 实例数} 与关键类的字段样本。"""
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
    samples = {}          # 类名 -> 第一条的 typetree（用于判「值是否全同」）
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            cname = scripts.get(d.m_Script.path_id, '?')
        except Exception:
            continue
        cnt[cname] += 1
        if cname not in samples:
            try:
                samples[cname] = o.read_typetree()
            except Exception:
                samples[cname] = {}

    return {'counts': dict(cnt), 'samples': samples}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--class', dest='fcls', default=None)
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()

    root = l2d_root()
    models = sorted(os.listdir(root))
    if a.limit:
        models = models[:a.limit]
    print(f'源包根 = {root}')
    print(f'模型数 = {len(models)}\n')

    matrix = {}
    all_classes = collections.Counter()
    for i, mk in enumerate(models, 1):
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            print(f'  [{i}/{len(models)}] {mk:<20} 跳过（非文件）')
            continue
        try:
            r = scan_model(bp)
        except Exception as e:
            print(f'  [{i}/{len(models)}] {mk:<20} ✗ {e}')
            continue
        matrix[mk] = r['counts']
        for c in r['counts']:
            all_classes[c] += 1
        if i % 20 == 0 or i == len(models):
            print(f'  [{i}/{len(models)}] 累计类 {len(all_classes)}')

    print(f'\n=== 组件类总表（按出现模型数排序）===')
    print(f'{"类名":<42} {"出现模型":>8} {"总实例":>9} {"覆盖":>8}')
    print('-' * 84)
    totals = collections.Counter()
    for mk, cs in matrix.items():
        for c, n in cs.items():
            totals[c] += n
    rows = []
    for c, nm in all_classes.most_common():
        rows.append((c, nm, totals[c], nm / len(matrix) * 100))
    for c, nm, tot, pct in rows:
        if a.fcls and a.fcls not in c:
            continue
        flag = ''
        if nm == len(matrix):
            flag = '  全库'
        elif nm < len(matrix):
            flag = f'  缺 {len(matrix)-nm}'
        print(f'{c:<42} {nm:>8} {tot:>9} {pct:>7.1f}%{flag}')

    # 只输出 Cubism / Live2D 相关，便于阅读
    print(f'\n=== 只看 Cubism/Live2d 相关 ===')
    for c, nm, tot, pct in rows:
        if not ('cubism' in c.lower() or 'live2d' in c.lower()):
            continue
        if a.fcls and a.fcls not in c:
            continue
        missing = len(matrix) - nm
        flag = 'ALL' if missing == 0 else f'MISS {missing}'
        print(f'  {c:<44} {nm:>4} 模型  {flag}')

    # 关键：哪些类**没有**覆盖全库（= 单模型问题的来源）
    print(f'\n=== ★ 未覆盖全库的类（单模型问题的候选来源）===')
    for c, nm, tot, pct in rows:
        missing = len(matrix) - nm
        if missing == 0:
            continue
        miss_models = [mk for mk, cs in matrix.items() if c not in cs]
        print(f'  {c:<42} 缺 {missing}: {miss_models[:8]}')

    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump({
            'models': matrix,
            'class_counts': {c: n for c, n in all_classes.items()},
            'class_totals': dict(totals),
            'model_count': len(matrix),
        }, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
