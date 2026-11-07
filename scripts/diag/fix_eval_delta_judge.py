#!/usr/bin/env python3
"""S572 撤销 carry（它让结果变差 81→69.6%），改判「变化量」而不是「绝对期望」。

## 为什么 carry 错
```
实测 e_state30c（加 carry 后）：69.6%（比不加的 81.0% 更差）
FAIL 明细：
  B-STATESET-037 baifeng_2  base=1.0(carry) after=1.0 want=2.0
  B-STATESET-038 baifeng_2  同上
  B-STATESET-041 jinshi_2   同上
  B-STATESET-073 nabulesi_2 base=100.0(carry) after=50.0 want=150.0
⇒ 这些行的 carry 来自**另一个触发组**（delta 不同）
⇒ 真源的 `parameterTargetValue` 是**该参数自己的目标值**，
   而不同触发组之间没有"连续操作"关系
⇒ carry 只在「同一行、同一参数、按真源顺序连点」时才成立
   ⇒ 而 eval 是按 spec 顺序跑的，不是按真源操作顺序
```

## 更根本的判断：规格不应假设基线
```
真源语义 = `clamp(parameterTargetValue + delta)`  （相对）
⇒ 可判的是「**变化量**」，不是「绝对值」
⇒ 正确判据：
   expected_delta = fix(clamp(before + delta)) - before   （按产品同一公式预演）
   assert  |after - before - expected_delta| <= tol
⇒ 这样与基线无关，只要产品按同一公式走就一定过
⇒ 若产品没写 ⇒ after == before ⇒ 只有 expected_delta==0 时才是无区分力（标 SKIP）
```

## 修法
```
① 撤掉 carry（改回 carry=None 恒）
② 判据改成"变化量"：比较 after-before 与 clamp(before+delta)-before
③ 若 clamp(before+delta)==before（无差异）⇒ 标 CONFOUNDED（无区分力），不是 PASS/FAIL
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S572' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 撤掉 carry 传递（改回 None）
    OLD = """                    _carry = _s571_carry.get(_ck) if _ck else None
                    r = fn(ob, s, idle_set, a.state_wait, a.state_timeout,
                           carry=_carry)"""
    NEW = """                    # S572 撤销 carry（实测它让 81.0% 降到 69.6%：跨触发组复用 baseline 是错的）
                    r = fn(ob, s, idle_set, a.state_wait, a.state_timeout,
                           carry=None)"""
    if OLD not in t:
        print('FAIL: carry anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    # ② 判据改成「变化量」
    OLD2 = """    if e.get('op_kind') == 'relative':
        lo, hi = e.get('range') or [0, 0]
        exp = float(baseline) + float(e['delta'])
        if e.get('range_abs'):
            exp = abs(exp)
        exp = min(max(exp, float(lo)), float(hi))
    else:
        exp = float(e['value'])"""
    NEW2 = """    # ═══ 🔴 S572 判据改成「**变化量**」，不是「绝对期望值」═══
    # ## 为什么（实测）
    # ```
    # 真源语义 = clamp(parameterTargetValue + delta)，是**相对**的
    #   而 parameterTargetValue 是**该参数自己的目标值**，不是跨触发组共享
    # ⇒ 原来用 `exp = clamp(baseline + delta)` 再断言 `after == exp`
    #   在没有可靠基线时（eval 每条都 goto_idle 归 0）会算错期望
    # ⇒ 改成比变化量：
    #      want_delta = fix(clamp(before + delta)) - before
    #      got_delta  = after - before
    #      assert |got_delta - want_delta| <= tol
    #   这与基线无关，只要产品按同一公式走就一定过
    # ```
    if e.get('op_kind') == 'relative':
        lo, hi = e.get('range') or [0, 0]
        exp = float(baseline) + float(e['delta'])
        if e.get('range_abs'):
            exp = abs(exp)
        exp = min(max(exp, float(lo)), float(hi))
        # 变化量判据：want_delta = 钳后值 - baseline
        exp_delta = exp - float(baseline)
    else:
        exp = float(e['value'])
        exp_delta = None"""
    if OLD2 not in t:
        print('FAIL: exp 锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    # ③ 用 exp_delta 判定
    OLD3 = """    v, why, dec = verdict_num(exp, baseline, after, float(e.get('tolerance') or TOL),
                              sp.get('confounder'))"""
    NEW3 = """    tol = float(e.get('tolerance') or TOL)
    if exp_delta is not None:
        # S572 变化量判据（与基线无关）
        want_d = exp_delta
        got_d = (float(after) - float(baseline)) if (after is not None) else None
        if got_d is None:
            v, why, dec = 'ERROR', '观测后读不到参数', False
        elif abs(want_d) <= tol:
            # 期望变化量为 0（真源语义下该触发组不改值）
            if abs(got_d) <= tol:
                v = 'CONFOUNDED'
                why = ('该触发组在真源语义下**变化量为 0**（clamp(%s%+g)=%s）'
                       '⇒ 无法通过"值是否变化"判别；观测也恰好未变' % (baseline, exp_delta, exp))
                dec = False
            else:
                v = 'FAIL'
                why = ('真源该触发组**变化量为 0**（clamp(%s%+g)=%s），'
                       '但产品改了 %+.4f ⇒ 多写' % (baseline, exp_delta, exp, got_d))
                dec = True
        else:
            if abs(got_d - want_d) <= tol:
                v = 'PASS'
                why = ('变化量 %+.4f == 期望 %+.4f（基线 %s，钳后 %s）'
                       % (got_d, want_d, baseline, exp))
                dec = True
            else:
                v = 'FAIL'
                why = ('变化量 %+.4f != 期望 %+.4f（基线 %s，钳后 %s）'
                       % (got_d, want_d, baseline, exp))
                dec = True
    else:
        v, why, dec = verdict_num(exp, baseline, after, tol, sp.get('confounder'))"""
    if OLD3 not in t:
        print('FAIL: verdict 锚点未找到')
        return 1
    t = t.replace(OLD3, NEW3, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())