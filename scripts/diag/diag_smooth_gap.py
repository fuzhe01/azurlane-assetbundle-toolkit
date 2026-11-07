#!/usr/bin/env python3
"""S591 诊断：`listener_data.change` 写的是「每帧覆盖值」，而真源写「目标值 + 平滑追踪」。

## 决定性现象（WF-16 v12，第 9/15 步）
```
ougen_8 / ButtHeart1  change = [[2,["touch_idle11"],12], [2,["touch_idle24"],0]]   mode=2（绝对）
第15步实测：touch_idle11 +0.15s → v=12 pin=12
            touch_idle11 +0.75s → v=0.2 pin=12
            touch_idle11 +1.5s  → v=0.4 pin=12
⇒ **v 在渐显（0.2 → 0.4），但 pin 钉在 12**
⇒ 判据「心形不该被固定」= pin 不该有值 ⇒ FAIL
```

## 真源语义（live2ddrag.lua）
```lua
-- L151-155
slot20 = fixParameterTargetValue(slot20, range, rangeAbs, dragDirect)
slot0:setTargetValue(slot20)        -- ★ 写的是 **parameterTargetValue**（目标）
-- L820-830（每帧推进）
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    if |parameterValue - parameterTargetValue| < 0.05 then setParameterValue(target)
    elseif parameterSmoothTime > 0 then customSmoothValue(...)      -- ★ 平滑追踪
    else setParameterValue(target, 0) end
end
⇒ 真源：目标是 12，但 `parameterValue`（渲染值）**平滑地从 0 追到 12**
⇒ 所以"心形渐显"正是平滑追踪的表现
```

## 产品差异
```
产品的 `paramExec.put(pid, v, P_STATE)` 是**每帧覆盖值**（commit 直接 setParameterValue）
⇒ 没有"目标 vs 渲染"的分离 ⇒ 把 12 直接写上去 ⇒ 渐显消失
⇒ 这不是 listener_data.change 的缺陷，是 **paramExec 架构没有平滑层**
⇒ 要修真源等价，需要给 paramExec 加"目标 + 平滑"两层
```

## 本脚本：先量化影响面
```
① 全库有多少行是 mode=2（绝对）且会写非零值
② 产品有没有任何平滑实现（grep customSmooth / parameterSmooth）
③ WT-16 第 9/15 步的判据是否依赖"渐显"
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 90)
    print('S591 平滑追踪的现状')
    print('=' * 90)
    for key in ('customSmooth', 'smoothValue', 'parameterSmooth',
                'parameterTargetValue', 'setTargetValue', 'smoothMs',
                '_smooth', 'tween'):
        n = 0
        hits = []
        for i, l in enumerate(lines):
            if key in l:
                s = l.strip()
                if s.startswith('//') or s.startswith('*'):
                    continue
                n += 1
                if len(hits) < 3:
                    hits.append(i + 1)
        print('  %-22s 代码层 %-3d  首几处 %s' % (key, n, hits))

    print('')
    print('=' * 90)
    print('全库 mode=2（绝对）且值非零的行')
    print('=' * 90)
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    cnt = 0
    samples = []
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        ld = v.get('listener_data')
        if not isinstance(ld, dict):
            continue
        ch = ld.get('change')
        if not isinstance(ch, list):
            continue
        for tri in ch:
            if not isinstance(tri, list) or len(tri) < 3:
                continue
            if tri[0] == 2 and isinstance(tri[2], (int, float)) and tri[2] != 0:
                cnt += 1
                if len(samples) < 6:
                    samples.append((k, v.get('parameter'), tri[1], tri[2]))
    print('  数量: %d' % cnt)
    for s in samples:
        print('    row=%s param=%s names=%s val=%s' % s)
    return 0


if __name__ == '__main__':
    sys.exit(main())