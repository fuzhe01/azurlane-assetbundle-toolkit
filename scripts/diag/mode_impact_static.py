#!/usr/bin/env python3
"""静态度量：真源 mode 分布 + 我们改动的影响面（不启动浏览器）。

## 目的
在跑运行时验收前，先确认「改动范围」是否符合预期：
· mode=1（Override）2310 行 ⇒ 行为**应零变化**
· mode=2（Additive） 195 行 ⇒ 行为**应改变**

## 判据
按 `ship_l2d_map.json`（前端实际加载的那份）统计，而不是按源数据：
因为只有导出了的条目才会真正进入 STOGS。
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    p = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    d = json.load(open(p, encoding='utf-8'))

    print('=' * 92)
    print('前端实际加载的 ship_l2d_map.json：mode 分布')
    print('=' * 92)

    # 只统计 circle 类（ensureStateToggles 只用 circle）
    c_all = collections.Counter()
    c_circle = collections.Counter()
    n_rows = 0
    n_circle = 0
    for mk, rows in d.items():
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            n_rows += 1
            m = r.get('mode')
            c_all[m] += 1
            if r.get('kind') == 'circle':
                n_circle += 1
                c_circle[m] += 1

    print(f'\n总条目 {n_rows}')
    print(f'  其中 kind==circle（真正进 STOGS 的）: {n_circle}')
    print(f'\nmode 分布（全部条目）: {dict(c_all)}')
    print(f'mode 分布（circle 条目）: {dict(c_circle)}')

    # 按 §224 的映射
    def blend_of(m):
        return {1: 'Override', 2: 'Additive', 3: 'Multiply'}.get(m, 'Override')

    print('\n' + '=' * 92)
    print('映射结果（mode → BlendMode）')
    print('=' * 92)
    for m in sorted(c_circle, key=lambda x: (x is None, x)):
        n = c_circle[m]
        b = blend_of(m)
        print(f'  mode={m}  →  {b:<10} {n:>5} 条  '
              f'{"（行为不变）" if b == "Override" else "（★ 行为改变）"}')

    # 受影响的模型
    print('\n' + '=' * 92)
    print('受影响的模型（有 mode=2 Additive 条目的）')
    print('=' * 92)
    affected = []
    for mk, rows in d.items():
        hit = [r for r in (rows or [])
               if isinstance(r, dict) and r.get('kind') == 'circle' and r.get('mode') == 2]
        if hit:
            affected.append((mk, len(hit), [r.get('draw') for r in hit if r.get('draw')]))
    affected.sort(key=lambda x: -x[1])
    print(f'  共 {len(affected)} 个模型')
    for mk, n, draws in affected[:15]:
        print(f'    {mk:<22}{n} 条  {draws}')

    print('\n' + '=' * 92)
    print('【结论】')
    print('=' * 92)
    n_add = c_circle.get(2, 0)
    n_ovr = c_circle.get(1, 0) + c_circle.get(None, 0)
    print(f'  进 STOGS 的 {n_circle} 条里：')
    print(f'    Override（行为完全不变）: {n_ovr}')
    print(f'    Additive（行为会变）    : {n_add}')
    print()
    if n_add == 0:
        print('  ⚠️ circle 类里没有 mode=2 ⇒ 本次改动**实际影响 0 条**')
        print('     ⇒ 说明 Additive 的条目都在 action/drag 类，而 STOGS 只取 circle')
        print('     ⇒ 需要把 blend 接进 **drag 类**路径，才有实际效果')
    else:
        print(f'  ⇒ 本改动影响 {n_add} 条（{len(affected)} 个模型），其余 {n_ovr} 条零变化')
        print('  ⇒ 可做 A/B 对照：只在优雅模型上验差异')


if __name__ == '__main__':
    sys.exit(main())
