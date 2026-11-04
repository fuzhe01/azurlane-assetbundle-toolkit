#!/usr/bin/env python3
"""查清 `paintingface` 到底是什么、与 Live2D 表情的关系。

## 背景（用户的提示救了一次）

我之前一直在 `live2d/` 目录里找 `.exp3`，结论是「不在客户端」。
但项目里**早就有** `scripts/extract_paintingface.py`，它处理的是
`files/AssetBundles/paintingface/`（**2261 个 bundle**）—— 从未提取过
（`Output/Paintingface` 不存在）。

## 要回答的问题
1. `paintingface` bundle 里装的是什么（Texture2D？编号 1/2/3？）
2. 它与 `live2d/` 里的模型是什么关系（同名？还是立绘专用？）
3. **它是不是就是 `ship_skin_expression.json` 里那些编号的表情贴图**

## 判据
- 若有 `Texture2D` 且名字/索引是 1..N ⇒ 与 expression 表的编号对应 ⇒ **这就是表情定义的一部分**
- 若与 live2d 无同名 ⇒ 那是**静态立绘**的表情（不是 Live2D 表情）

用法:
  py -3 scripts/diag/paintingface_probe.py
"""
import os
import sys
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def probe_one(bp):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bp)
    types = collections.Counter()
    tex = []
    for o in env.objects:
        types[o.type.name] += 1
        if o.type.name == 'Texture2D':
            try:
                t = o.read()
                tex.append((getattr(t, 'm_Name', '') or '',
                            getattr(t, 'm_Width', 0), getattr(t, 'm_Height', 0)))
            except Exception:
                pass
    return dict(types), tex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', type=int, default=5)
    a = ap.parse_args()

    face_dir = os.path.join(P.AB, 'paintingface')
    l2d_dir = os.path.join(P.AB, 'live2d')
    if not os.path.isdir(face_dir):
        print(f'✗ 不存在: {face_dir}')
        return 2

    pf = set(os.listdir(face_dir))
    l2d = set(os.listdir(l2d_dir)) if os.path.isdir(l2d_dir) else set()
    inter = sorted(pf & l2d)

    print('=' * 88)
    print('paintingface 探测')
    print('=' * 88)
    print(f'paintingface bundle  {len(pf)} 个')
    print(f'live2d 模型          {len(l2d)} 个')
    print(f'**同名交集**         {len(inter)} 个')
    print(f'  样例: {inter[:12]}')

    if not inter:
        print('\n⇒ 与 live2d **无同名** ⇒ 这是**静态立绘**的表情，与 Live2D 无关')
    else:
        print(f'\n⇒ 有 {len(inter)} 个与 live2d 同名，需逐个确认是共享还是巧合')

    # 抽样 dump
    names = list(inter)[:a.samples] or sorted(pf)[:a.samples]
    print(f'\n抽样 {len(names)} 个:')
    for nm in names:
        bp = os.path.join(face_dir, nm)
        if not os.path.isfile(bp):
            continue
        try:
            types, tex = probe_one(bp)
        except Exception as e:
            print(f'  {nm}: ✗ {e}')
            continue
        print(f'\n  ▌{nm}')
        print(f'     类型: {types}')
        if tex:
            print(f'     Texture2D {len(tex)} 个:')
            for t in tex[:8]:
                print(f'        name={t[0]!r}  {t[1]}×{t[2]}')
        else:
            print('     （无 Texture2D）')

    # 与 expression 表的键对照
    exp_path = r'D:\AzurLaneData\CN\ShareCfg\ship_skin_expression.json'
    if os.path.isfile(exp_path):
        import json
        with open(exp_path, encoding='utf-8') as f:
            exp = json.load(f)
        paints = {v.get('painting') for v in exp.values()
                  if isinstance(v, dict) and v.get('painting')}
        print(f'\nexpression 表 painting 数: {len(paints)}')
        print(f'  ∩ paintingface: {len(paints & pf)}')
        print(f'  ∩ live2d:       {len(paints & l2d)}')
        print(f'  paintingface 有但 expression 无: {len(pf - paints)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
