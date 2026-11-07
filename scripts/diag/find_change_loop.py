#!/usr/bin/env python3
"""S553 修 state_set 的 delta 选取：按「能否产生差异」挑条目。

## 决定性证据（S552 实测）
```
B-STATESET-028  beilaosenlin_2/dxbz4  range=[0,1] start=0  **delta=-1**
   真源 change = [[1,["touch_drag3"],**+1**], [1,["touch_idle18"],-1]]
   ⇒ 正负都有，生成器挑了 **-1**
   ⇒ clamp(0 + (-1), [0,1]) = **0** ⇒ 观测 0 ≠ 期望 1 ⇒ FAIL

B-STATESET-034  anninvwang_2/touch_drag8  range=[0,3] delta=-3
   真源 4 条里 3 条是 **+3**，生成器挑了 -3

B-STATESET-034  ankelejqi_4/touch_drag9  range=[0,10] delta=-10
   真源只有 [[touch_idle14, **-10**]] ⇒ 这一条在 baseline=0 下**天然无差异**
```

## 根因
```
生成器取 `val` 时**没有考虑符号与 range/start 的关系**：
  baseline（观测起点）通常 = start_value（多为 0 = 下界）
  ⇒ delta < 0 且下界=0 ⇒ clamp(0+delta)=0 ⇒ **与基线相同** ⇒ 必然 FAIL
```

## 修法（在挑 val 处加优选 + 无法产生差异则不生成）
```
① 候选列表里优先选 `clamp(start_value + d) != start_value` 的 d
② 同优先条件下，优先选**正** d（baseline 多为下界）
③ 全部候选都无法产生差异 ⇒ **不生成该条规格**，并报出
   ⇒ 而不是生成一个必然 FAIL 的规格（那会污染通过率）
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S553' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找取 val 的循环（listener_data.change 的遍历）
    tgt = None
    for i, l in enumerate(lines):
        if 'for' in l and ('change' in l or 'entry' in l or 'tri' in l) and i > 540:
            tgt = i
            break
    if tgt is None:
        print('FAIL: cannot find change-loop')
        return 1
    print('change 循环 L%d: %s' % (tgt + 1, lines[tgt].strip()[:95])

    # 打印该循环后 25 行供人工确认
    for k in range(tgt, min(tgt + 25, len(lines))):
        print('%5d | %s' % (k + 1, lines[k][:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())