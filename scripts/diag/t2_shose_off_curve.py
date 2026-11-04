#!/usr/bin/env python3
"""`ShoseOff` 的 -1 档到底管什么（离线读 motion 曲线，零浏览器）。

## 假设
`ShoseOff` 值域 [-1,0,1] 三态。面板只切 0/1 ⇒ **-1 档永远到不了**。
若 -1 档是「两脚都脱」，那 T2「双脚鞋联动没实现」的根因就在这里。

## 判据
1. 扫全部 motion，看 `ShoseOff` 曲线里出现过哪些值（尤其有没有 -1）
2. 若动作里 `ShoseOff` 取过 -1 ⇒ 证明 -1 是有效档位，面板缺它是缺陷
3. 若动作里从未取过 -1 ⇒ -1 可能是保留值，面板只切 0/1 是对的
"""
import collections
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def curve_vals(curve):
    seg = curve.get('Segments') or []
    if len(seg) < 2:
        return []
    vals = [seg[1]]
    i = 2
    while i < len(seg):
        t = seg[i]
        if t in (0, 2, 3):
            if i + 2 >= len(seg):
                break
            vals.extend([seg[i + 1], seg[i + 2]])
            i += 3
        elif t == 1:
            if i + 6 >= len(seg):
                break
            vals.extend(seg[i + 1:i + 7])
            i += 7
        else:
            break
    return vals


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
    params = sys.argv[2:] if len(sys.argv) > 2 else ['ShoseOff', 'Param352', 'Param233']

    mdir = os.path.join(L2D, model, 'motion')
    files = sorted(glob.glob(os.path.join(mdir, '*.motion3.json')))
    print('=' * 88)
    print(f'{model}: {len(files)} 个 motion 里 {params} 的取值')
    print('=' * 88)

    found = collections.defaultdict(list)     # param -> [(motion, min, max, const?)]
    for f in files:
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        mname = os.path.basename(f).replace('.motion3.json', '')
        for c in d.get('Curves') or []:
            pid = c.get('Id')
            if pid not in params:
                continue
            vals = curve_vals(c)
            if not vals:
                continue
            lo, hi = min(vals), max(vals)
            found[pid].append({'motion': mname, 'lo': lo, 'hi': hi,
                               'const': abs(hi - lo) < 1e-6, 'first': vals[0]})

    for pn in params:
        hs = found.get(pn) or []
        print(f'\n--- {pn}: 出现在 {len(hs)} 个 motion ---')
        if not hs:
            print('  （无曲线）')
            continue
        allvals = sorted({round(h['first'], 2) for h in hs if h['const']})
        print(f'  恒定值出现: {allvals}')
        lo_all = min(h['lo'] for h in hs)
        hi_all = max(h['hi'] for h in hs)
        print(f'  总取值范围: [{lo_all:.2f}, {hi_all:.2f}]')
        neg = [h for h in hs if h['lo'] < -1e-6]
        print(f'  出现过负值(<0) 的 motion: {len(neg)} 个')
        for h in neg[:6]:
            print(f'    {h["motion"]:<22} [{h["lo"]:.2f}, {h["hi"]:.2f}]')

    print()
    print('=' * 88)
    print('【结论】')
    print('=' * 88)
    so = found.get('ShoseOff') or []
    if so:
        lo_all = min(h['lo'] for h in so)
        if lo_all < -1e-6:
            print(f'  ⇒ 动作里 `ShoseOff` **取过负值**（最低 {lo_all:.2f}）')
            print(f'     ⇒ **-1 是有效档位**，面板 `lo=0 hi=1` 缺了它 ⇒ T2 根因确认')
        else:
            print(f'  ⇒ 动作里 `ShoseOff` **从未取负值**（最低 {lo_all:.2f}）')
            print(f'     ⇒ -1 可能是保留值，面板只切 0/1 是对的')
    return 0


if __name__ == '__main__':
    sys.exit(main())
