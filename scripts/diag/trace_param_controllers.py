#!/usr/bin/env python3
"""C：查清 TouchIdle1 那 6 个 param（touch_drag3/6/9/12/15/18）由谁控制。

## 要回答的问题
`TouchIdle1` 的 6 行各带 param=range=[0,1] 的开关。
点击该区时，游戏按「哪个 param 命中 range」选动作。
**那这些 param 平时怎么变成 1 的？** 不搞清这个，改了也不知道怎么验证。

## 扫描维度（全库，不只 shengluyisi_5）
```
① 哪些区的配置里 `param` == 目标名（= 点击它会把该 param 设为目标值）
② 哪些 action 的 motion3 曲线里**驱动**该参数（曲线变化会改它的值）
③ 哪些行的 state_sets / listener_data 提到它
④ sprite/moc3 里该参数是否真的存在
```
## 产出
逐 param 给出控制来源清单，供下一步实现与验证使用。
"""
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import paths as P                      # noqa: E402

GAL = os.path.join(P.OUT, 'gallery_v2')
TARGETS = ['touch_drag3', 'touch_drag6', 'touch_drag9',
           'touch_drag12', 'touch_drag15', 'touch_drag18']
MODEL = 'shengluyisi_5'


def main():
    sm = json.load(open(os.path.join(GAL, 'ship_l2d_map.json'), encoding='utf-8'))
    rows = sm.get(MODEL) or []
    print('=== %s：%d 行配置 ===' % (MODEL, len(rows)))

    # ① 哪些行的 param 命中目标
    print('\n① 配置里 param == 目标（点击这些区会写该参数）:')
    for t in TARGETS:
        who = [r for r in rows if str(r.get('param') or '').lower() == t.lower()]
        if who:
            for r in who:
                print('   %-16s ← draw=%-14s kind=%-8s action=%s target=%s'
                      % (t, r.get('draw'), r.get('kind'), r.get('action'), r.get('target')))
        else:
            print('   %-16s ← （本模型无任何区的 param 指向它）' % t)

    # ② motion 曲线里驱动该参数
    print('\n② motion3 曲线里驱动该参数的动作组:')
    md = os.path.join(P.OUT, 'Live2D', MODEL, 'motion')
    drive = {t: [] for t in TARGETS}
    for f in sorted(os.listdir(md)):
        if not f.endswith('.motion3.json'):
            continue
        g = f[:-len('.motion3.json')]
        try:
            j = json.load(open(os.path.join(md, f), encoding='utf-8'))
        except Exception:
            continue
        ids = {str(c.get('Id')) for c in (j.get('Curves') or [])
               if c.get('Target') == 'Parameter'}
        for t in TARGETS:
            if t in ids:
                drive[t].append(g)
    for t in TARGETS:
        print('   %-16s ← %s' % (t, drive[t][:8] if drive[t] else '（无曲线驱动）'))

    # ③ state_sets / listener_data
    print('\n③ 配置里 state_sets / listener_data 提到该参数:')
    for t in TARGETS:
        hits = [r for r in rows if t in json.dumps(r, ensure_ascii=False)]
        other = [r for r in hits
                 if str(r.get('param') or '').lower() != t.lower()]
        if other:
            for r in other[:3]:
                print('   %-16s ← draw=%s kind=%s' % (t, r.get('draw'), r.get('kind')))
        else:
            print('   %-16s ← （除自身 param 外无其它引用）' % t)

    # ④ 参数是否存在于 moc3
    print('\n④ 参数是否真存在于 moc3:')
    try:
        mp = json.load(open(os.path.join(GAL, 'moc3_params.json'), encoding='utf-8'))
        have = set(x.lower() for x in (mp.get(MODEL) or []))
        for t in TARGETS:
            print('   %-16s %s' % (t, '✅ 存在' if t.lower() in have else '⛔ 不在参数表'))
    except Exception as e:
        print('   读 moc3_params 失败:', e)


if __name__ == '__main__':
    sys.exit(main())