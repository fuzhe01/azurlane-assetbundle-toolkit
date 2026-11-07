#!/usr/bin/env python3
"""S506 判定：idle 组常值是 0，但实测停 8.35 ⇒ 是「产品未复位」还是「我的等待不够」？

## 关键事实（已核实）
```
idle/ButtHeart1 Segments = [0,0, 0,8, 0]
⇒ Cubism 常量曲线语义：Segments=[0, 0, time, 8, value]
   开头 0,0 = 曲线类型 0（Linear）+ 段数 0？
   实际这是 **Constant** 段：Length=8s，Value=**0**
⇒ idle 组明确要求 ButtHeart1 = **0**

state_sets: touch_idle24 ⇒ 0（明文表态）
            touch_idle11 ⇒ 12
⇒ 两者都表示"该动作播完后参数应归 0/12"
```

## 实测（第15步第3次）
```
轨迹末8: idle, v=8.3502（恒等）
⇒ 已回 idle 组，但值 8.35 ≠ 0
⇒ 两种可能：
   H-B1 产品未把参数复位到 idle 定值 ⇒ **真缺陷**
   H-B2 我的等待窗口不够（8.35 是某条 tween 的中间态，还没到 0）
```

## 判据
```
① 8.3502 是否是"某条 tween 的合理中间值"？（若 peak=12，8.35 恰在 12→0 途中）
② 我的窗口 14s 是否够？（touch_idle24 Duration=4.0 + smooth=3000 ⇒ 理论 ≤7s）
③ 关键：**恒等不变**说明不是"还在动"，而是"停住了"
   ⇒ 恒等 + 偏离目标 ⇒ **H-B1 真缺陷**
```

⚠️ 但本节目的目标是"心形不被固定"，即「pin 不该把心形钉住」。
   若产品确实停在 8.35，那是另一类缺陷（复位不彻底），不是 pin 问题。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    print('=' * 78)
    print('S506 8.35 恒等的性质判定')
    print('=' * 78)

    # ① 读 touch_idle24 完整曲线，看 12→0 的路径里 8.35 在第几秒
    p = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'motion',
                     'touch_idle24.motion3.json')
    if os.path.isfile(p):
        j = json.load(open(p, encoding='utf-8'))
        meta = j.get('Meta') or {}
        print('\n[①] touch_idle24 Duration=%s' % meta.get('Duration'))
        hit = [c for c in (j.get('Curves') or [])
               if str(c.get('Id')) == 'ButtHeart1']
        for c in hit:
            segs = c.get('Segments')
            print('     Segments = %s' % segs)
            if segs and len(segs) >= 5:
                # [0,12, 1,1.333,8, 2.667,4, 4,0] 是 Bezier
                print('     ⇒ 起始 %s → 终点 %s' % (segs[1], segs[-1]))
                # 8.35 大致落在 12→0 的什么位置
                s0, s1 = float(segs[1]), float(segs[-1])
                if abs(s0 - s1) > 0.01:
                    frac = (s0 - 8.3502) / (s0 - s1)
                    print('     ⇒ 8.3502 在单调区间的 %.1f%% 处' % (frac * 100))

    # ② idle 组要求值
    p2 = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'motion',
                      'idle.motion3.json')
    if os.path.isfile(p2):
        j2 = json.load(open(p2, encoding='utf-8'))
        hit2 = [c for c in (j2.get('Curves') or [])
                if str(c.get('Id')) == 'ButtHeart1']
        for c in hit2:
            print('\n[②] idle 组要求 ButtHeart1 = %s（Segments=%s）'
                  % (c.get('Segments')[-1], c.get('Segments')))

    print('')
    print('=' * 78)
    print('⇒ 若 [②] 要求 0 而实测恒 8.35 ⇒ **产品未复位到 idle 定值**')
    print('   ⇒ 这是独立缺陷（复位不彻底），与"pin 固定"是两类问题')
    print('   ⇒ 判据：需要单独一条"复位彻底性"验证，不能混在第15步')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())