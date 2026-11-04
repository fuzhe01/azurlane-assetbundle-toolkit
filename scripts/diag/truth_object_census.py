#!/usr/bin/env python3
"""验证 EMPTY_REF 结论是否可靠：扫单个模型的**全部对象类型清单**。

## 为什么要这一步（防止假阳性）

`truth_pptr_resolve.py` 报出三个 PTR_ONLY 类的 PPtr **全是 path_id=0**，
而且 4 个模型无一例外。这个结论「太整齐」，有两种可能：

1. **真相**：游戏运行时从别处加载这些数据（资产里确实是空的）
2. **我的读法有问题**：UnityPy 的 `read_typetree` 可能读不到某些 PPtr，
   或者这些对象在别的 AssetBundle 里

## 判据（决定性）
扫一个模型的**全部对象**，列出类型清单（含 ScriptableObject / MonoBehaviour 的类名）：
- 若清单里**有** `CubismExpressionList` / `CubismFadeMotionList` / `CubismMaskTexture` 等
  对象，但控制器 PPtr 是 0 ⇒ **prefab 未连线**（资产被剥离/或运行时装）
- 若清单里**没有**这些对象 ⇒ 它们确实不在这个包里（需另外的包或运行时生成）

## 同时验证 UnityPy 读法
对同一个 bundle，用两种方式读同一个 PPtr：
· `read_typetree()`（本脚本一直用）
· `read()` 后直接取属性
两路结果必须一致，否则 typetree 读法不可信。

用法:
  py -3 scripts/diag/truth_object_census.py --ship baerdimo_5
  py -3 scripts/diag/truth_object_census.py --ship abeikelongbi_3
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def census(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    bp = os.path.join(l2d_root(), ship)
    if not os.path.isfile(bp):
        raise SystemExit(f'✗ 包不存在: {bp}')
    env = UnityPy.load(bp)

    # ① 全部对象按 Unity 类型统计
    types = collections.Counter()
    for o in env.objects:
        types[o.type.name] += 1

    # ② MonoBehaviour 按脚本类名统计
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    mono = collections.Counter()
    mono_by_id = {}
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cn = scripts.get(o.read().m_Script.path_id, '?')
        except Exception:
            cn = '?'
        mono[cn] += 1
        mono_by_id[o.path_id] = cn

    # ③ ScriptableObject 与其它 Asset 类型（这些就是「载荷」的候选宿主）
    asset_types = {k: v for k, v in types.items()
                   if k in ('TextAsset', 'ScriptableObject', 'MonoBehaviour',
                            'Mesh', 'Texture2D', 'Material')}

    # ④ 逐个 MonoBehaviour 找 PPtr 字段（列出所有非 0 的）
    obj_count = len(env.objects)
    print(f'\n=== {ship} ===')
    print(f'  总对象数 {obj_count}')
    print(f'\n  Unity 类型分布:')
    for k, v in types.most_common(20):
        print(f'    {k:<28}{v:>6}')

    print(f'\n  MonoBehaviour 按脚本类名（前 30）:')
    for k, v in mono.most_common(30):
        print(f'    {k:<40}{v:>6}')

    # ⑤ 关键：有没有 Cubism 的 *List / *Texture / Expression 类对象
    want_keys = ('Expression', 'Fade', 'Mask', 'Pose', 'UserData')
    hits = [(k, v) for k, v in mono.items() if any(w in k for w in want_keys)]
    print(f'\n  ★ 与 Expression/Fade/Mask/Pose/UserData 相关的组件:')
    if hits:
        for k, v in sorted(hits):
            print(f'    {k:<44}{v}')
    else:
        print('    （无）')

    # ⑥ 两类读法对照：读 CubismExpressionController 的 ExpressionsList
    print(f'\n  ★ 读法对照（CubismExpressionController.ExpressionsList）')
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        if mono_by_id.get(o.path_id) != 'CubismExpressionController':
            continue
        # 路线 A：typetree
        try:
            tt = o.read_typetree()
            a_val = tt.get('ExpressionsList')
        except Exception as e:
            a_val = f'ERR {e}'
        # 路线 B：直接 read() 取属性
        try:
            d = o.read()
            b_val = getattr(d, 'ExpressionsList', '<无属性>')
            b_readable = repr(b_val)[:120]
        except Exception as e:
            b_readable = f'ERR {e}'
        print(f'    typetree : {json.dumps(a_val, default=str) if not isinstance(a_val,str) else a_val}')
        print(f'    read()   : {b_readable}')
        break

    return {'types': dict(types), 'mono': dict(mono),
            'has_payload_class': bool(hits)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    a = ap.parse_args()
    ships = a.ship or ['baerdimo_5', 'abeikelongbi_3']
    for s in ships:
        census(s)
    return 0


if __name__ == '__main__':
    sys.exit(main())
