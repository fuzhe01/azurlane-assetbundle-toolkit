#!/usr/bin/env python3
"""S505 判定 idle 组把 ButtHeart1 固定在 8.35 是产品行为还是缺陷。

## 现象（第15步第3次）
```
采样轨迹(末8) = [{'g':'idle','v':8.3502}, {'g':'idle','v':8.3502}, ...] 恒 8.35
⇒ 已回到 idle 组，但值停在 8.3502，不回落到 0
```

## 待判
```
H-A idle 组的曲线本来就把 ButtHeart1 定在某个值（例如 const 8.35）
     ⇒ 那不是缺陷，是我的判据错（要求"趋向 0"而产品语义是"回到 idle 组的定值"）
H-B 产品没把该参数复位（残留上次动作的值）
     ⇒ 真缺陷
```

## 判据（离线读曲线即可）
```
① idle.motion3.json 里 ButtHeart1 的曲线是什么？（有没有、什么值）
② curve_nature 里 ougen_8/idle/ButtHeart1 的性质（const/anim/none）
③ state_sets 里 idle 组对该参数表了什么态？
```
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = 'ougen_8'
PARAM = 'ButtHeart1'


def main():
    print('=' * 78)
    print('S505 %s / %s 在 idle 组的真实语义' % (MODEL, PARAM))
    print('=' * 78)

    # ① idle.motion3.json
    mdir = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion')
    p = os.path.join(mdir, 'idle.motion3.json')
    if os.path.isfile(p):
        j = json.load(open(p, encoding='utf-8'))
        meta = j.get('Meta') or {}
        print('\n[①] idle.motion3.json  Duration=%s' % meta.get('Duration'))
        hit = [c for c in (j.get('Curves') or [])
               if str(c.get('Id')) == PARAM]
        if hit:
            for c in hit:
                print('     ButtHeart1 曲线: Segments=%s' % (c.get('Segments')))
        else:
            print('     **idle 组里没有 ButtHeart1 曲线**')
    else:
        print('\n[①] idle.motion3.json 不存在')

    # ② curve_nature
    cn = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                    'curve_nature.json'), encoding='utf-8'))
    nat = ((cn.get('models') or {}).get(MODEL) or {})
    print('\n[②] curve_nature 中该参数出现的组与性质:')
    found = {g: v[PARAM] for g, v in nat.items()
             if isinstance(v, dict) and PARAM in v}
    for g in sorted(found):
        print('     %-14s %s' % (g, found[g]))

    # ③ state_sets
    mc = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                     'motion_chain.json'), encoding='utf-8'))
    ss = ((mc.get('models') or {}).get(MODEL) or {}).get('state_sets') or {}
    print('\n[③] state_sets 里对该参数的表态:')
    hit2 = [(k, v[PARAM]) for k, v in ss.items()
            if isinstance(v, dict) and PARAM in v]
    for k, v in hit2[:10]:
        print('     组 %-14s ⇒ %s' % (k, v))
    if not hit2:
        print('     **没有任何 state_sets 表它**')

    # ④ 结论
    print('')
    print('=' * 78)
    idle_has = bool([c for c in ((json.load(open(p, encoding='utf-8')).get('Curves') or [])
                                  if os.path.isfile(p) else [])
                     if str(c.get('Id')) == PARAM]) if os.path.isfile(p) else False
    if idle_has:
        print('⇒ idle 组**有** ButtHeart1 曲线 ⇒ 8.35 可能是该曲线的常值')
        print('   ⇒ **H-A**：产品语义是"回到 idle 的定值"，我的判据"趋向 0"错了')
    else:
        print('⇒ idle 组**没有**该参数曲线 ⇒ 8.35 是残留 ⇒ **H-B**：真缺陷')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())