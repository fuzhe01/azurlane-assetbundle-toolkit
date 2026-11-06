#!/usr/bin/env python3
"""§353 归属审计：`state_sets` / `state_set_by_group` 里的参数必须 ∈ 本模型 moc3。

## 判据（审核给的硬判据）
```
每个模型的 state_sets / sbg 里出现的**每个参数名**，
都必须存在于该模型 moc3 的 parameter.ids 里
⇒ 出现外来参数 = 串模型 = 污染
```

## 期望
```
state_sets 含外来参数的模型：**0**
sbg        含外来参数的模型：**0**
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')


def main():
    mc = json.load(open(os.path.join(G, 'motion_chain.json'), encoding='utf-8'))
    mp = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    models = mc.get('models') or {}
    print(f'模型 {len(models)}，moc3 参数表 {len(mp)} 个模型')

    bad_ss, bad_sbg = [], []
    n_ss = n_sbg = 0
    for m, o in models.items():
        own = set(mp.get(m) or [])
        for g, v in (o.get('state_sets') or {}).items():
            for p in (v or {}):
                n_ss += 1
                if p not in own:
                    bad_ss.append((m, g, p))
        for g, v in (o.get('state_set_by_group') or {}).items():
            for p in (v or {}):
                n_sbg += 1
                if p not in own:
                    bad_sbg.append((m, g, p))

    print(f'\n=== state_sets ===')
    print(f'  条目总数 {n_ss}，外来参数 {len(bad_ss)}')
    for x in bad_ss[:6]:
        print(f'    ✗ {x[0]} / {x[1]} / {x[2]}')
    print(f'\n=== state_set_by_group ===')
    print(f'  条目总数 {n_sbg}，外来参数 {len(bad_sbg)}')
    for x in bad_sbg[:6]:
        print(f'    ✗ {x[0]} / {x[1]} / {x[2]}')

    # 自测（已知答案）
    print('\n=== 自测 ===')
    o = models.get('ougen_8') or {}
    ss = o.get('state_sets') or {}
    ok = True
    for g, want in (('touch_idle11', {'ButtHeart1': 12}),
                    ('touch_idle12', {'KissShow': 7}),
                    ('touch_idle24', {'ButtHeart1': 0, 'KissShow': 0})):
        got = ss.get(g)
        good = got == want
        print(f'  {"✅" if good else "❌"} ougen_8/{g} = {got}')
        ok = ok and good
    print(f'  ougen_8 state_sets 组数 {len(ss)}（期望 3）')

    print('\n' + ('✅ 归属审计通过' if (not bad_ss and not bad_sbg and ok)
                  else '❌ 仍有污染 —— 未通过'))
    return 0 if (not bad_ss and not bad_sbg and ok) else 1


if __name__ == '__main__':
    sys.exit(main())