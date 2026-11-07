#!/usr/bin/env python3
"""S556 按审核的正确修法：`change` 每项 = 一个触发组，**逐条生成**，不挑不删。

## 审核的核心纠正（我核实成立）
```
live2ddrag.lua L138-171 逐字：
    for slot14 = 1, #slot0.listenerChange do
        slot15 = listenerChange[slot14]
        slot18 = slot15[3]                        -- 值
        if table.contains(slot15[2], slot10) then -- slot10 = 当前事件名
            slot20 = parameterTargetValue + slot18   (相对)
             或  slot20 = slot18                     (绝对)
⇒ **每一项 = 「当触发组 ∈ slot15[2] 时，把值设为 slot15[3]」**
⇒ **不是"同一触发的候选池"** ⇒ 不能"挑一个代表"
⇒ 必须**按触发组逐条生成**
```

## 我上一版（S554）错在哪
```
S554 我加了「clamp(start+d)==start 就跳过」
⇒ 那是基于"候选池"的错误假设
⇒ 正确做法：
   · clamp(start+d) != start ⇒ 生成"断言变成 X"
   · clamp(start+d) == start ⇒ 生成"断言**保持不变**"（仍是可 FAIL 的判据）
   · 只有**整行 change 为空**时才不生成
```

## 但 S554 的跳过逻辑**必须先撤掉**，否则会漏生成
```
S554 加了 `continue` ⇒ 无差异的触发组被整条丢弃
⇒ 必须改为：**不 continue**，而是把 expect 换成"保持不变"形态
```

## 本脚本
```
① 撤掉 S554 的 continue（改回不只跳过的形态）
② 把「无差异」改成断言保持不变：
   expect = {'op_kind':'relative','delta':d,...,'expect_same':True}
   ⇒ 让 eval 侧知道这是"值应不变"的判据
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


OLD_S554 = """            if op_kind == 'relative' and int(r.get('range_abs') or 0) == 1:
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
"""

NEW_S556 = """            # ═══ 🔴 S556 撤掉 S554 的「跳过」—— 按触发组**逐条生成** ═══
            # ## S554 错在哪（审核纠正，我核实成立）
            # ```
            # S554 以为 `change` 多项是"同一触发的候选池"，于是加了
            #   `if clamp(start+d)==start: continue`（跳过无差异的）
            # ⇒ 但 live2ddrag.lua L138-171 的循环语义是：
            #     for each change 项: if table.contains(该项触发组, 当前事件名) then 写入
            #   ⇒ **每一项 = 一个不同的触发组**，不是候选池
            # ⇒ 跳过 = **漏生成该触发组的规格**
            # ```
            # ## 正确形态
            # ```
            # · clamp(start+d) != start ⇒ 断言「值变成 clamp(start+d)」
            # · clamp(start+d) == start ⇒ 断言「值**保持不变**」（仍可 FAIL：
            #   若产品错误地改了这个值，这条就红）
            # ⇒ 只有**整行 change 为空**时才不生成
            # ```
            _s556_same = False
            if op_kind == 'relative' and int(r.get('range_abs') or 0) == 1:
                _rng0 = r.get('range') or [0, 0]
                _sv0 = r.get('start_value')
                if isinstance(_sv0, (int, float)) and isinstance(val, (int, float)):
                    _base = clamp(float(_sv0), _rng0, True)
                    _eff = clamp(float(_sv0) + float(val), _rng0, True)
                    _s556_same = (abs(_eff - _base) < 1e-9)
"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S556' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if OLD_S554 not in t:
        print('FAIL: S554 block not found')
        return 1
    t = t.replace(OLD_S554, NEW_S556, 1)

    # 在 expect 构造里带上 expect_same
    OLD_EXPECT = """                expect = {'param': param, 'op_kind': 'relative', 'delta': float(val),
                          'tolerance': 0.02, 'range': rng, 'range_abs': ra,
                          'formula': 'clamp(baseline + delta)',
                          'observe_after': '动作播完并回落待机之后'}"""
    NEW_EXPECT = """                expect = {'param': param, 'op_kind': 'relative', 'delta': float(val),
                          'tolerance': 0.02, 'range': rng, 'range_abs': ra,
                          'formula': 'clamp(baseline + delta)',
                          # S556 无差异的触发组 ⇒ 断言「值保持不变」（仍可 FAIL）
                          'expect_same': bool(_s556_same),
                          'observe_after': '动作播完并回落待机之后'}"""
    if OLD_EXPECT not in t:
        print('WARN: expect 锚点未找到（可能已改）')
    else:
        t = t.replace(OLD_EXPECT, NEW_EXPECT, 1)

    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 -> %s' % md5(P))
    return 0


if __name__ == '__main__':
    sys.exit(main())