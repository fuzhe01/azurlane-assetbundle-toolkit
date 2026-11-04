#!/usr/bin/env python3
"""全库 TextAsset 清单：找出源包里**除了 physics3 之外**的所有外部配置。

## 为什么这是「直接落实真源」的关键一步

`truth_missing_dump3.py` 证明三个未提取类都是 `PTR_ONLY`：
```
CubismExpressionController.ExpressionsList  → PPtr
CubismFadeController.CubismFadeMotionList    → PPtr
CubismMaskController._maskTexture            → PPtr
```
⇒ **载荷不在 MonoBehaviour 里，而在被指向的 TextAsset 里。**

而 `SOURCE_OF_TRUTH.md` D-1 记载：「源包 TextAsset **只有 `physics3` 一个**，没有 model3.json」
—— 那条结论**只验过 physics3 的存在，没验过还有别的什么**。

若源包里其实还有 `exp3` / `fade3` / `pose3` / `userdata3` 等，
⇒ **它们就是这三类功能的真源**，一次导出即可全部落实，
不需要再逐 bug 破译「表情为什么不对」「淡入淡出为什么不对」。

## 判据
1. 列出每个模型的全部 TextAsset（名字 + m_Script 路径 + 字节数）
2. 按 `m_Name` 归类，统计跨模型出现率
3. 对每个类别，dump 前 200 字节判断格式（JSON？Cubism 的 .exp3 是 JSON）

用法:
  py -3 scripts/diag/truth_textasset_inventory.py
  py -3 scripts/diag/truth_textasset_inventory.py --models 6 --dump physics3
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

OUT = os.path.join(P.ROOT, '.diag', 'truth_textasset_inventory.json')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def scan(bp):
    """返回该包里所有 TextAsset 的 (name, size, head)。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bp)
    out = []
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        try:
            d = o.read()
            name = getattr(d, 'm_Name', '') or ''
            raw = getattr(d, 'm_Script', b'') or b''
            if isinstance(raw, str):
                raw = raw.encode('utf-8', 'replace')
            out.append({'name': name, 'size': len(raw),
                        'head': raw[:180].decode('utf-8', 'replace')})
        except Exception as e:
            out.append({'name': '<?>', 'size': -1, 'head': repr(e)[:120]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', type=int, default=0, help='0=全量')
    ap.add_argument('--dump', default=None, help='打印某类 TextAsset 的头部')
    a = ap.parse_args()

    root = l2d_root()
    models = sorted(os.listdir(root))
    if a.models:
        models = models[:a.models]
    print(f'模型数 = {len(models)}')
    print('=' * 88)

    per_model = {}
    name_stats = collections.Counter()
    size_stats = collections.defaultdict(list)
    heads = collections.defaultdict(set)

    for i, mk in enumerate(models, 1):
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            continue
        try:
            ta = scan(bp)
        except Exception as e:
            print(f'  {mk}: ✗ {e}')
            continue
        per_model[mk] = ta
        for t in ta:
            name_stats[t['name']] += 1
            size_stats[t['name']].append(t['size'])
            heads[t['name']].add(t['head'][:100])
        if i % 30 == 0 or i == len(models):
            print(f'  [{i}/{len(models)}] 已扫，累计 TextAsset 类 {len(name_stats)}')

    print('\n' + '=' * 88)
    print('TextAsset 全表（按出现模型数排序）')
    print(f'{"m_Name":<30}{"出现":>7}{"总计":>7}{"大小范围":>22}')
    print('-' * 88)
    for name, n in name_stats.most_common():
        ss = [x for x in size_stats[name] if x >= 0]
        rng = f'{min(ss)}~{max(ss)} B' if ss else '?'
        tot = sum(1 for m in per_model.values() for t in m if t['name'] == name)
        flag = '  全库' if n == len(per_model) else ''
        print(f'{name:<30}{n:>7}{tot:>7}{rng:>22}{flag}')

    print('\n' + '=' * 88)
    print('★ 与 Cubism 配置相关的（会被 PTR_ONLY 类引用）')
    interesting = [n for n in name_stats
                   if any(k in n.lower() for k in
                          ('physics', 'exp', 'fade', 'pose', 'userdata', 'model3',
                           'mask', 'motion'))]
    if not interesting:
        print('  （无）⇒ SOURCE_OF_TRUTH D-1 的「只有 physics3」成立')
    for n in interesting:
        print(f'  {n}: {name_stats[n]} 模型，大小 {min(size_stats[n])}~{max(size_stats[n])} B')
        for h in list(heads[n])[:2]:
            print(f'     头: {h[:140]}')

    if a.dump:
        print('\n' + '=' * 88)
        print(f'dump {a.dump}')
        for h in list(heads.get(a.dump, []))[:3]:
            print(f'  {h}')

    # 结论
    print('\n' + '=' * 88)
    print('结论')
    missing_targets = ['exp3', 'fade', 'pose3', 'userdata3', 'mask']
    found = {}
    for k in missing_targets:
        hits = [n for n in name_stats if k.lower() in n.lower()]
        found[k] = hits
        for h in hits:
            print(f'  {k} 对应 TextAsset: {h}（{name_stats[h]} 模型）')
    if not any(found.values()):
        print('  全部未找到')
        print('  ⇒ 三个 PTR_ONLY 类的载荷 PPtr 指向的对象**不在这个 bundle 里**')
        print('     可能：① 在同 bundle 的其他 AssetBundle（依赖包）')
        print('           ② 是 Unity 的 ScriptableObject 而非 TextAsset')
        print('     下一步：解析 PPtr 的 m_FileID 看指向哪个外部文件')

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'per_model': per_model,
                   'name_counts': dict(name_stats)}, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
