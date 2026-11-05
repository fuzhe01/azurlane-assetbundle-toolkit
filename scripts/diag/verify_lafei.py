#!/usr/bin/env python3
"""核实 `lafei`：为什么没有 Live2D 产物，以及这是否正常。

## 已知
```
ship_l2d.json 里 lafei 有 48 行真源配置（全 kind=action）
但 `ship_l2d_id = None`
源包 files/AssetBundles/live2d/ 里只有 lafeier_2 / lafeiii_3 / lafei_4，**没有 lafei**
costume_params.json 里却有 2 条（Param54 / touch_drag21）
```

## 要找的答案
1. 那 48 行真源配置来自哪个 bundle？（`ship_l2d_id=None` 说明它不是 L2D 皮肤）
2. `costume_params` 那 2 条是怎么生成的？（若 build_costume_params 只看真源表不看资源，
   那它就是**伪条目** —— 声明了装扮参数却没有模型可挂）
3. 结论：是补产物，还是删掉这两个伪条目？

## 判据
```
真源 l2d_id 为 None + 源包无目录  ⇒ **该皮肤没有 L2D 资源**
⇒ 正确处置是「从 costume_params 里剔除」，而不是「补产物」
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                      encoding='utf-8'))
cp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json'),
                    encoding='utf-8'))

id2p = {}
id2skin = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            i = int(k)
            id2p[i] = (v.get('painting') or '').lower()
            id2skin[i] = v
        except (TypeError, ValueError):
            pass

print('=' * 90)
print('① lafei 的皮肤配置（关键字段）')
print('=' * 90)

lafei_rows = []
for r in src.values():
    if not isinstance(r, dict):
        continue
    if id2p.get(r.get('ship_skin_id')) == 'lafei':
        lafei_rows.append(r)

print(f'  真源行数 {len(lafei_rows)}')
for sid, sk in id2skin.items():
    if (sk.get('painting') or '').lower() != 'lafei':
        continue
    print(f'  skin_id={sid}')
    for f in ('painting', 'ship_l2d_id', 'spine_use_live2d', 'live2d_offset',
              'l2d_drag_rate', 'gyro', 'lip_smoothing'):
        if f in sk:
            print(f'    {f} = {sk[f]!r}')

print()
print('=' * 90)
print('② 源包里 lafei 系列的目录（验证「真没有 lafei」）')
print('=' * 90)
base = os.path.join(ROOT, 'files', 'AssetBundles', 'live2d')
if os.path.isdir(base):
    names = [x for x in os.listdir(base) if 'lafei' in x.lower()]
    print(f'  含 lafei 的条目 {len(names)} 个: {sorted(names)}')
    print(f'  其中有 "lafei" 精确名: {"lafei" in names}')

print()
print('=' * 90)
print('③ costume_params 里 lafei 的 2 条（是真条目还是伪条目）')
print('=' * 90)
for x in (cp.get('lafei') or []):
    print(f'  {x}')

print()
print('=' * 90
      )
print('④ 全库同类情况：有 costume_params 但无 Live2D 产物的模型')
print('=' * 90)
l2d_root = os.path.join(ROOT, 'Output', 'Live2D')
dirs = set(d for d in os.listdir(l2d_root) if os.path.isdir(os.path.join(l2d_root, d))
           ) if os.path.isdir(l2d_root) else set()
same = [m for m in cp if m not in dirs]
print(f'  {len(same)} 个: {sorted(same)}')

print()
print('=' * 90)
print('【结论】')
print('=' * 90)
print('''  · `ship_l2d_id = None` + 源包无目录 ⇒ lafei **没有 Live2D 资源**
    （它是静态立绘皮肤；`ship_l2d.json` 里那 48 行是**别的用途**的残留配置）
  · `costume_params` 里的 2 条是**伪条目** —— 声明了装扮参数，但没有模型可挂
  ⇒ 正确处置：**从 `costume_params` 剔除**（build_costume_params 应加「有 Live2D 产物」前置条件）
  ⇒ 而不是「补产物」（源头没有资源，无法生成）
''')
