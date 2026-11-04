#!/usr/bin/env python3
"""扫 live2d 源包里**全部 MonoBehaviour 的类名**，找 Azur Lane 自写的 Live2D 交互类。

背景（docs/C3_C4_ANSWER_2026-11-04.md）：
  `global-metadata.dat` 里出现了两个**不在官方 Cubism SDK 里**的符号：
    · `RaycastDrawable`                              （方法名）
    · `CubismHitDrawable`  ← 来自 `Assets\\Libraries\\Live2D\\Cubism\\Framework\\CubismHitDrawable.cs`
  官方 SDK 的对应物是 `CubismRaycastable`（`...Framework\\Raycasting\\CubismRaycastable.cs`）。
  ⇒ Azur Lane 自己改了一版，`CubismHitDrawable` 很可能就是 C4 判据的载体。

本脚本要回答的问题：
  ① `CubismHitDrawable` 在源包里**有没有实例**（挂在 GameObject 上）？
  ② 如果有，它带**哪些序列化字段**、值是什么？
  ③ 与 `CubismRaycastable` 的数量/宿主 GameObject 名是否一一对应？

输出：逐模型打印类名分布；对目标类逐个 dump 字段（`read_typetree()` 拿原始字典，
不依赖 Il2Cpp 类型定义，因为资产里存的是 UnityEngine 序列化格式）。

用法:
  py -3 scripts/diag/c4_hitdrawable_scan.py                       # 3 个样本模型
  py -3 scripts/diag/c4_hitdrawable_scan.py --ship ougen_8
  py -3 scripts/diag/c4_hitdrawable_scan.py --all --max-print 3   # 全量普查（只打印汇总）
"""
import os
import sys
import json
import collections
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

L2D_ROOT = None


def l2d_root():
    """live2d 源包根目录（走 paths.py，不硬编码）。"""
    global L2D_ROOT
    if L2D_ROOT is None:
        root = P.archive_root()
        if not root:
            raise SystemExit('✗ 找不到资产根目录（设置 AL_ARCHIVE_ROOT）')
        L2D_ROOT = os.path.join(root, 'files', 'AssetBundles', 'live2d')
    return L2D_ROOT


def bundle_path(ship):
    root = l2d_root()
    cand = [os.path.join(root, ship), os.path.join(root, ship + '.bundle')]
    for c in cand:
        if os.path.exists(c):
            return c
    # 有些是「目录/文件同名」或带 hash 后缀，做一次模糊匹配
    try:
        for n in os.listdir(root):
            if n.startswith(ship):
                return os.path.join(root, n)
    except Exception:
        pass
    return None


def scan_one(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    bp = bundle_path(ship)
    if not bp:
        return {'ship': ship, 'error': 'bundle not found'}
    env = UnityPy.load(bp)

    scripts = {}
    for o in env.objects:
        if o.type.name != 'MonoScript':
            continue
        try:
            d = o.read()
            scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
        except Exception:
            pass

    gb = {}
    for o in env.objects:
        if o.type.name != 'GameObject':
            continue
        try:
            gb[o.path_id] = o.read().m_Name
        except Exception:
            pass

    class_cnt = collections.Counter()
    per_class = collections.defaultdict(list)   # 类名 -> [(go名, 字段字典)]

    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            cname = scripts.get(d.m_Script.path_id, '?')
        except Exception:
            continue
        gname = ''
        try:
            gname = gb.get(d.m_GameObject.path_id, '')
        except Exception:
            pass
        class_cnt[cname] += 1
        if cname in ('CubismHitDrawable', 'CubismRaycastable', 'Live2dChar',
                     'CubismDrawable', 'CubismRenderer', 'CubismModel'):
            fields = None
            try:
                tt = o.read_typetree()
                fields = {k: v for k, v in tt.items() if not k.startswith('m_') or k in ('m_Name',)}
            except Exception as e:
                fields = {'_typetree_error': repr(e)}
            per_class[cname].append((gname, fields))

    return {
        'ship': ship,
        'bundle': os.path.relpath(bp, l2d_root()),
        'mono_total': sum(class_cnt.values()),
        'class_cnt': dict(class_cnt.most_common(40)),
        'per_class': {k: v for k, v in per_class.items()},
    }


def summarize(r, max_print=3):
    if r.get('error'):
        print(f'  ✗ {r["ship"]}: {r["error"]}')
        return
    print(f'\n=== {r["ship"]}  ({r["bundle"]})  MonoBehaviour={r["mono_total"]} ===')
    targets = ['CubismHitDrawable', 'CubismRaycastable']
    for t in targets:
        n = r['class_cnt'].get(t, 0)
        mark = '  ← 找到了' if n else '  （不存在）'
        print(f'  {t:24s} = {n}{mark}')
    # 其余类只挑 Live2D 相关
    others = [(k, v) for k, v in r['class_cnt'].items()
              if ('cubism' in k.lower() or 'live2d' in k.lower()) and k not in targets]
    print(f'  其它 Cubism/Live2d 类 {len(others)} 个:')
    for k, v in others[:12]:
        print(f'    {k:34s} {v}')

    for t in targets:
        rows = r['per_class'].get(t) or []
        if not rows:
            continue
        print(f'\n  --- {t} 字段 dump（前 {min(len(rows), max_print)} / 共 {len(rows)}) ---')
        for gname, fields in rows[:max_print]:
            print(f'    GO="{gname}"  fields={json.dumps(fields, ensure_ascii=False, default=str)[:400]}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--max-print', type=int, default=3)
    a = ap.parse_args()

    root = l2d_root()
    print(f'live2d 源包根 = {root}')
    if a.ship:
        ships = a.ship
    else:
        names = sorted(os.listdir(root))
        # 挑之前已知有大量 Raycastable 的（aersasi_3 67 个 / ougen_8 44 个）
        pref = [s for s in names if s.startswith(('aersasi_3', 'ougen_8', 'yilishabai_6'))]
        ships = pref or names[:3]
    if a.all:
        ships = sorted(os.listdir(root))
        print(f'全量 {len(ships)} 个包\n')

    agg = collections.Counter()
    hit_models = []
    for s in ships:
        r = scan_one(s)
        agg[r.get('class_cnt', {}).get('CubismHitDrawable', 0) and 'HitDrawable' or ''] += 0
        n_hit = r.get('class_cnt', {}).get('CubismHitDrawable', 0)
        n_ray = r.get('class_cnt', {}).get('CubismRaycastable', 0)
        agg['模型数'] += 1
        agg['有 HitDrawable 的模型'] += 1 if n_hit else 0
        agg['HitDrawable 总数'] += n_hit
        agg['Raycastable 总数'] += n_ray
        if n_hit:
            hit_models.append((s, n_hit, n_ray))
        if not a.all:
            summarize(r, a.max_print)

    print('\n=== 汇总 ===')
    for k, v in agg.items():
        print(f'  {k}: {v}')
    if hit_models:
        print(f'\n  有 CubismHitDrawable 的模型 {len(hit_models)} 个:')
        for s, nh, nr in hit_models[:20]:
            print(f'    {s}: HitDrawable={nh}  Raycastable={nr}')
            if not a.all:
                summarize(scan_one(s), a.max_print)
    else:
        print('\n  ⚠️ 全部样本里 **没有** CubismHitDrawable 实例')
    return 0


if __name__ == '__main__':
    sys.exit(main())
