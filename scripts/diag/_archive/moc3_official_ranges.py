#!/usr/bin/env python3
"""用官方 py-moc3 读参数值域 —— 零启发式，零浏览器。

## 为什么换到这条路
前面折腾了 6 轮启发式解析（SOT 偏移、段长度、排列检验、64 字节对齐…），
全部撞在「名字表是变长、且文件里有多个名字表」上。
**py-moc3 是官方格式实现**，`from_file` 直接给出结构化的 section。

## 发现
```
gaoxiong_7: MOC3 v5 (LE)
  Parts 110 / Deformers 768 / Art Meshes 767 / Parameters 275
  parameter_ids 前 8: ['l2d_hx','Touch_drag30','kz1','Touch_drag31',...]
  ⇒ meta 的 params 也是 275 条 —— 完全一致
```

⇒ **这个模型的运行时参数就是 275 个。** 若 `Touch_drag21` 不在其中，
    那它根本不是这个模型的参数（源码里的 `Touch_drag21` 是 `draw_able_name`，
    或属于别的 skin）。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')

import moc3


def param_ranges(path):
    """返回 {name: (min, max, default)}"""
    m = moc3.Moc3.from_file(path)
    ids = list(m.parameter_ids)
    out = {}
    # 尝试从 section 读 min/max/default
    for sec_name in ('ParameterMinimumValues', 'parameter_min_values',
                     'parameter_minimum_values', 'param_min'):
        try:
            arr = m.get(sec_name)
            if arr is not None:
                print(f'  (section {sec_name} 命中)')
                break
        except Exception:
            arr = None
    # 直接看有哪些 section 名
    try:
        keys = m.summary()
    except Exception:
        keys = None
    return ids, m


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
    p = os.path.join(L2D, model, '%s.moc3' % model)
    print('=' * 88)
    print(f'{model}.moc3  (py-moc3)')
    print('=' * 88)

    m = moc3.Moc3.from_file(p)
    ids = list(m.parameter_ids)
    print(f'  参数数 {len(ids)}')

    # 找参数值域 section
    print('\n  探查可用 section:')
    for name in sorted(dir(m)):
        if name.startswith('_'):
            continue
        try:
            v = getattr(m, name)
        except Exception:
            continue
        if isinstance(v, (list, tuple)) and len(v) > 0:
            print(f'    {name}: len={len(v)}  head={str(v[:3])[:70]}')

    print('\n【drag/touch 参数】')
    dr = [x for x in ids if 'drag' in x.lower() or 'touch' in x.lower()]
    print(f'  {len(dr)} 个: {dr[:20]}')

    print('\n【关键核对】')
    for t in ('Touch_drag19', 'Touch_drag20', 'Touch_drag21'):
        print(f'  {t}: {"在 parameter_ids" if t in ids else "不在 parameter_ids"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
