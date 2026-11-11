#!/usr/bin/env python3
"""导出 moc3 的 ArtMeshes / Parts / Deformers 声明数（D1c 的基线，S1047）。

## 为什么需要（审核第十五轮 ❌8）
```
`verify_d1_d5.py:337` 写「无 drawable 声明基线 ⇒ 只能记录不能判」，
理由是「moc3 是 v2、offset 表不在 0x08」
⇒ **理由被证伪**：`ougen_8.moc3` 头 `4d4f4333 05000000` ⇒ **version=5**
   `py-moc3` 的 `CountIdx.ART_MESHES = 4`，`Moc3.from_file()` 直接可读
⇒ 基线**可得** ⇒ D1c 应从 `None` 改成真判（moc3 声明数 vs 运行时 getDrawableCount）
```

## API（实测 ougen_8）
```
obj = moc3.Moc3.from_file(path)
obj.counts        # list：[Parts, Deformers, Warp, Rotation, **ArtMeshes**, **Parameters**, ...]
obj.summary()     # 人读字符串："MOC3 v5 (LE)\n…Art Meshes: 842\nParameters: 582\n…"
moc3.CountIdx.ART_MESHES = 4 / PARAMETERS = 5 / PARTS = 0 / DEFORMERS = 1
```
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

L2D = os.path.join(_ROOT, 'Output', 'Live2D')
OUT = os.path.join(_ROOT, 'Output', 'gallery_v2', 'moc3_drawables.json')

import moc3  # noqa: E402

I_PARTS = int(moc3.CountIdx.PARTS)
I_DEF = int(moc3.CountIdx.DEFORMERS)
I_DRAW = int(moc3.CountIdx.ART_MESHES)
I_PARM = int(moc3.CountIdx.PARAMETERS)


def main():
    by_model = {}
    errs = {}
    n = 0
    for m in sorted(os.listdir(L2D)):
        d = os.path.join(L2D, m)
        if not os.path.isdir(d):
            continue
        moc = next((f for f in os.listdir(d) if f.lower().endswith('.moc3')), None)
        if not moc:
            continue
        p = os.path.join(d, moc)
        try:
            o = moc3.Moc3.from_file(p)
            c = o.counts
            by_model[m] = {'drawables': int(c[I_DRAW]),
                           'parameters': int(c[I_PARM]),
                           'parts': int(c[I_PARTS]),
                           'deformers': int(c[I_DEF]),
                           'moc': moc}
            n += 1
        except Exception as e:  # noqa: BLE001
            errs[m] = str(e)[:80]

    json.dump({'n': n, 'by_model': by_model, 'errors': errs,
               'note': 'py-moc3 直接读 moc3 声明数（CountIdx：PARTS=0 / DEFORMERS=1 / '
                       'ART_MESHES=4 / PARAMETERS=5）。D1c 用它当 drawable 基线；'
                       'moc3 是 v5，不是 v2（旧注释的理由错）'},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('导出 %d 个模型（失败 %d）⇒ %s' % (n, len(errs), OUT))
    for m in sorted(by_model)[:3]:
        v = by_model[m]
        print('  %-20s draw=%4d parm=%4d parts=%3d def=%4d'
              % (m, v['drawables'], v['parameters'], v['parts'], v['deformers']))
    if errs:
        print('  失败样例:', list(errs.items())[:3])
    return 0


if __name__ == '__main__':
    sys.exit(main())