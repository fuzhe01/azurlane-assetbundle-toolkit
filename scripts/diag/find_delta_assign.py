#!/usr/bin/env python3
"""S552 修 state_set 的 delta 选取：选「能产生差异」的那一条，而不是随便挑。

## 决定性证据（S551 实测）
```
B-STATESET-028  beilaosenlin_2/dxbz4   range=[0,1] start=0  delta=-1
   真源 listener_data.change = [[1,["touch_drag3"],**1**], [1,["touch_idle18"],-1]]
   ⇒ **正负都有**，生成器挑了 **-1**
   ⇒ clamp(0 + (-1), [0,1]) = **0** ⇒ 观测 0，期望 1 ⇒ FAIL
   ⇒ 若挑 **+1** ⇒ clamp(0+1)=1 ⇒ 与期望一致

B-STATESET-034  anninvwang_2/touch_drag8  range=[0,3] delta=-3
   真源 [[touch_idle1,3],[touch_idle3,3],[touch_idle8,**-3**],[touch_idle9,3]]
   ⇒ 4 条里 3 条是 +3，生成器挑了 **-3**

B-STATESET-034  ankelejqi_4/touch_drag9  range=[0,10] delta=-10
   真源 [[touch_idle14,**-10**]]  ← **只有一条负的**
   ⇒ 这条本身就无法在 baseline=0 下产生差异
```

## 根因
```
生成器挑 delta 时**没有考虑符号与 range 的关系**：
  baseline（观测起点）通常 = start_value 或当前值（多为 0）
  若 delta < 0 且 range 下界 = 0（或 baseline 已是下界）
  ⇒ clamp(baseline + delta) = baseline ⇒ **无差异** ⇒ 必然 FAIL
```

## 修法（生成时按"能产生差异"选条目）
```
优先选满足：clamp(start_value + delta) != start_value 的条目
  · 若有多条候选 ⇒ 优先选**正 delta**（baseline 多为下界）
  · 若全是负 delta 且无法产生差异 ⇒ **不生成该条规格**（并报出）
    ⇒ 而不是生成一个必然 FAIL 的规格
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S552' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找 state_set 生成段里 delta 的取值处
    tgt = None
    for i, l in enumerate(lines):
        if 'listener_data' in l and ('change' in l or 'ld' in l):
            # 往下找 delta 赋值
            for k in range(i, min(i + 40, len(lines))):
                if 'delta' in lines[k] and '=' in lines[k]:
                    tgt = k
                    break
            if tgt:
                break
    if tgt is None:
        # 退路：找所有含 'delta' 赋值的行
        cands = [i for i, l in enumerate(lines)
                 if 'delta' in l and '=' in l and 'get(' in l]
        if cands:
            tgt = cands[0]
    if tgt is None:
        print('FAIL: cannot find delta assignment')
        return 1
    print('delta 赋值处 L%d: %s' % (tgt + 1, lines[tgt].strip()[:100])
          if False else 'delta 赋值处 L%d: %s' % (tgt + 1, lines[tgt].strip()[:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())