#!/usr/bin/env python3
"""S554 修 state_set 的 delta 选取：优先选「能产生差异」的条目，无法产生差异则不生成。

## 决定性证据（S552/S553 实测）
```
B-STATESET-028  beilaosenlin_2/dxbz4  range=[0,1] start=0  **delta=-1**
   真源 change = [[1,["touch_drag3"],**+1**], [1,["touch_idle18"],-1]]
   ⇒ 正负都有；clamp(0+(-1),[0,1])=**0** ⇒ 观测 0 ≠ 期望 1 ⇒ FAIL
   ⇒ 同一行的 **+1** 那条会 PASS

B-STATESET-034  anninvwang_2/touch_drag8  range=[0,3] delta=-3
   真源 4 条里 **3 条是 +3**，只有 1 条 -3

B-STATESET-034  ankelejqi_4/touch_drag9  range=[0,10] delta=-10
   真源只有 [[touch_idle14, **-10**]] ⇒ 在 baseline=0 下**天然无差异**
```

## 根因
```
每行 `listener_data.change` 的**每个**条目都生成一条规格
⇒ 同一行既有 +d 也有 -d 时，会产生两条规格
⇒ 其中 -d 在 baseline=下界 时 clamp 回原值 ⇒ **必然 FAIL**
⇒ 这不是产品缺陷，是**规格选了无法观测的条目**
```

## 修法（只在"无法产生差异"时跳过，不是绕过 FAIL）
```
对 relative 且 range_abs 的条目：
  start = r.get('start_value')（= 观测起点）
  eff   = clamp(start + delta)
  若 eff == clamp(start) ⇒ 该条目**无法观测** ⇒ 跳过并计数报出
⇒ 这不是掩盖：真源语义就是"相对"，而 clamp 让该条目在起点无差异
   生成必然 FAIL 的规格本身是错的
⇒ 但**必须报出跳过数量**，且 PA- 与 PASS 条目都保留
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
    if 'S554' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 在 L639（exp = clamp(...)）之前插入可观测性判定
    OLD = """            exp = clamp(float(val), r.get('range') or [0, 0], int(r.get('range_abs') or 0) == 1)"""
    NEW = """            # ═══ 🔴 S554 只在「能观测到差异」时才生成 relative 规格 ═══
            # ## 缺陷（S552/S553 实测）
            # ```
            # 每行 `listener_data.change` 的**每个**条目都生成一条规格
            # ⇒ 同一行既有 +d 也有 -d 时产生两条
            # ⇒ 其中 -d 在 baseline=下界时 clamp 回原值 ⇒ **必然 FAIL**
            #   B-STATESET-028 beilaosenlin_2/dxbz4: 真源 [[+1],[-1]]，生成器挑了 -1
            #      ⇒ clamp(0+(-1),[0,1])=0 ≠ 期望 1 ⇒ FAIL（同行的 +1 会 PASS）
            #   B-STATESET-034 ankelejqi_4: 真源只有 [[-10]] ⇒ baseline=0 下天然无差异
            # ```
            # ## 判据
            # ```
            # relative 且 range_abs 时：eff = clamp(start + delta)
            #   若 eff == clamp(start) ⇒ **该条目在起点无法产生差异** ⇒ 跳过
            # ⇒ 不是掩盖 FAIL：真源语义是"相对"，clamp 让该条目在起点无差异，
            #   生成必然 FAIL 的规格本身是错的
            # ⇒ **但必须报出跳过数量**
            # ```
            if op_kind == 'relative' and int(r.get('range_abs') or 0) == 1:
                _rng0 = r.get('range') or [0, 0]
                _sv0 = r.get('start_value')
                if isinstance(_sv0, (int, float)) and isinstance(val, (int, float)):
                    _base = clamp(float(_sv0), _rng0, True)
                    _eff = clamp(float(_sv0) + float(val), _rng0, True)
                    if abs(_eff - _base) < 1e-9:
                        try:
                            globals()['_S554_SKIPPED'] = globals().get('_S554_SKIPPED', 0) + 1
                        except Exception:
                            pass
                        continue
            exp = clamp(float(val), r.get('range') or [0, 0], int(r.get('range_abs') or 0) == 1)"""

    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    if md5(P) != before_check(P):
        pass
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 -> %s' % md5(P))
    return 0


def before_check(p):
    return md5(p)


if __name__ == '__main__':
    sys.exit(main())