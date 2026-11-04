#!/usr/bin/env python3
"""T2 双脚鞋联动：离线核对 ShoseOff / Param352 的真实值域与驱动关系。

## 记录里的两个疑点
1. `costume_params.json` 说 `ShoseOff` 是 `kind=switch lo=0 hi=1`（两态）
   但 `gallery_src/index.html:1775` 注释说它是**三态（min=-1 / def=0 / max=1）**
   ⇒ 必须核对 moc3 真值域
2. `COSTUME_LINK['ougen_8'] = {ShoseOff: ['Param352']}`
   ⇒ 验证 `Param352` 是否真的存在、值域是多少

## 为什么先离线
`py-moc3` 毫秒级、零浏览器。先把「参数是否存在、值域多少」定死，
再走浏览器验交互 —— 否则又会在「参数名对不对」上浪费时间。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')

import moc3


def read(model):
    m = moc3.Moc3.from_file(os.path.join(L2D, model, '%s.moc3' % model))
    ids = list(m.get('parameter.ids'))
    mins = list(m.get('parameter.min_values'))
    maxs = list(m.get('parameter.max_values'))
    defs = list(m.get('parameter.default_values'))
    return {ids[i]: (mins[i], maxs[i], defs[i]) for i in range(min(len(ids), len(mins), len(maxs), len(defs)))}


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
    p = read(model)
    print('=' * 84)
    print(f'{model}: {len(p)} 个参数')
    print('=' * 84)

    targets = ['ShoseOff', 'Param352', 'Param233', 'Stock1', 'Stock2',
               'Param500', 'Param494']
    print(f'\n【T2 相关参数的真实值域】')
    for nm in targets:
        if nm in p:
            lo, hi, df = p[nm]
            states = ''
            if lo == -1 and hi == 1:
                states = '  ⇒ **三态**（-1/0/1）'
            elif lo == 0 and hi == 1:
                states = '  两态（0/1）'
            print(f'  {nm:<14} min={lo:>7.3f} max={hi:>7.3f} def={df:>6.3f}{states}')
        else:
            print(f'  {nm:<14} ❌ 不在参数表')

    # 三态参数普查（核对「三态」这个说法）
    print(f'\n【全库三态参数（min=-1,max=1）】')
    tri = [(nm, v) for nm, v in p.items() if v[0] == -1 and v[1] == 1]
    print(f'  {len(tri)} 个: {[nm for nm, _ in tri[:12]]}')

    print(f'\n【结论】')
    if 'ShoseOff' in p:
        lo, hi, df = p['ShoseOff']
        if lo == -1 and hi == 1:
            print(f'  ⇒ `ShoseOff` 真实值域 **[-1, 1]** = 三态 ⇒ '
                  f'`costume_params.json` 的 `lo=0 hi=1` 是**错的**（或它只是选了子区间）')
        else:
            print(f'  ⇒ `ShoseOff` 真实值域 [{lo}, {hi}]，与 costume_params 声明一致')
    if 'Param352' in p:
        print(f'  ⇒ `Param352` 存在（联动目标有效）')
    else:
        print(f'  ⇒ **`Param352` 不存在** ⇒ COSTUME_LINK 配了个无效目标！')
    return 0


if __name__ == '__main__':
    sys.exit(main())
