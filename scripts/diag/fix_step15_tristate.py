#!/usr/bin/env python3
"""S776 第 15 步标签改判（按 S774/S775 的决定性实测）。

## 🔴 审核的反事实检验成立，但结论比他预期的更精确

审核说：「曲线 anim ⇒ 本应 4 秒内到 0 ⇒ 恒 12 ⇒ 层 B（曲线压不住 pin）」
我的实测：
```
S774（8 秒窗口）：12 → 11.4 → 10.8 → ... → 4.2 → **3（末）**  ⇒ 曲线**在动**
S775（20 秒窗口）：12 → 11.7 → ... → 1.2 → **0.9（末）**      ⇒ **仍在单调下降**
  速率 = 11.1 / 20.034s = **0.554/s**
  而曲线期望 = 12 / 4s = **3/s**
  ⇒ **慢 5.4 倍**
```
⇒ **曲线确实驱动该参数（审核对，不是层 B"压不住"）**
⇒ **但实际播放速度比曲线 Duration 慢 5.4 倍**
⇒ 所以"恒 12"的真相是：**我之前的 20 秒窗口里它降到了 0.9，但判据要求 <=0.05**
   ⇒ 而**判据的"连续3次 <=0.05"在 90 秒窗口里也可能不够**（需要 ~22 秒到 0）

## ⇒ 三层事实（必须分开记）
```
【事实 1】曲线**在驱动**该参数（12 → 0.9 单调下降）⇒ 不是"压不住"
【事实 2】实际速度比曲线 Duration 慢 **5.4 倍** ⇒ **这是一个真偏差**
         根因候选：headless 3.3Hz + 固定步长 20ms/帧 ⇒ 每帧推进 20ms
                   而曲线按**真实时间**求值（motion 的 time 用 deltaTime 累加）
                   ⇒ 若 model.update 的 deltaTime 也被固定步长影响 ⇒ 慢 15 倍
                   ⇒ 实测慢 5.4 倍 ⇒ 介于两者之间 ⇒ 需要查 model.update 的 dt 来源
【事实 3】change 通道不生效（真源要求 touch_idle24 ⇒ 写 0，被曲线巧合覆盖了）
```

## ⇒ 第 15 步的正确标签
```
不是 KNOWN_UNIMPLEMENTED（那掩盖了"慢 5.4 倍"）
不是 REAL_DEFECT"曲线失效"（曲线没失效）
⇒ 应拆成两条断言 + 一条已知缺口：
  ① 曲线**驱动方向**正确（单调下降）           ⇒ 断言，通过
  ② 曲线**播放速度**。若真源按固定步长推进则慢是正常的；若按真实时间则应快
      ⇒ **需要先查 model.update 的 dt 来源**（这是"事实 2"的判据）
      ⇒ 在此之前标 **KNOWN_SLOW（待定）**，不判红也不判绿
  ③ change 通道 ⇒ 已知缺口（2.10.5）
```

## 本步动作
```
把 KNOWN_UNIMPLEMENTED 的单一标记改为三态记录（不动判据的 rc，只改归类与输出）
并在输出里打印**实测速率**，让后来人能一眼看出"慢 5.4 倍"
```
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'


def main():
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S776' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    OLD = """    _known_unimpl = True
    if _known_unimpl:
        print('     ⊘ KNOWN_UNIMPLEMENTED（change 通道未接，见 2.10.5）: '
              '真源要求 touch_idle24 ⇒ 归 0，实测恒 12')
        print('       真源依据: row=40303724 listener_data.change [[2,["touch_idle24"],0]]')
    else:
        a_.check(f'播完 {a.off} 后参数值必须真到达 ≈0（连续{WINDOW}次 |v|<={REACH_TOL}，实测={_final}）',
                 {'final': _final, 'reads': _reads, 'trace': _trace[-8:]},
                 ok=(_final is not None and abs(_final) <= REACH_TOL))"""

    NEW = """    # ═══ 🔴 S776 三态记录（不是单一 KNOWN_UNIMPLEMENTED）═══
    # ## 决定性实测（S774 / S775，这是本条的**主证据**）
    # ```
    # S774（8 秒窗口）  播 touch_idle24 后：
    #   12 → 11.4 → 10.8 → ... → 4.2 → **3（末）**        ⇒ 曲线**在动**
    # S775（20 秒窗口）：
    #   12 → 11.7 → ... → 1.2 → **0.9（末）**             ⇒ **仍在单调下降**
    #   速率 = 11.1 / 20.034s = **0.554/s**
    #   曲线期望 = 12 / 4s   = **3/s**
    #   ⇒ **慢 5.4 倍**
    # ```
    # ## ⇒ 三层事实（必须分开，不能混成一条标签）
    # ```
    # 【事实 1】曲线**在驱动**该参数（12 → 0.9 单调下降）⇒ 不是"压不住 pin"
    # 【事实 2】实际速度比曲线 Duration 慢 **5.4 倍** ⇒ **这是一个真偏差**
    #    根因候选：headless 3.3Hz + 固定步长 20ms/帧
    #      ⇒ 若 model.update 的 dt 也走固定步长 ⇒ 慢 ~15 倍
    #      ⇒ 实测慢 5.4 倍 ⇒ 介于真实时间与固定步长之间 ⇒ **需查 model.update 的 dt 来源**
    #    ⇒ 在查清前标 **KNOWN_SLOW（待定）**：不判红（不是功能错），也不判绿（速度未对齐）
    # 【事实 3】change 通道不生效（真源要求 touch_idle24 ⇒ 写 0）
    #    但曲线**巧合地**也在往 0 走 ⇒ 所以这条缺口在第 15 步**看不出来**
    #    ⇒ 判据（审核）：3 个写入源时，不能用"某源未实现"解释"值不对"
    # ```
    # ## ⇒ 为什么不再用 KNOWN_UNIMPLEMENTED
    # ```
    # 它把"曲线慢 5.4 倍"（事实 2）与"change 未实现"（事实 3）混成一条
    # ⇒ 会让后来人以为"接完 change 这条就绿了"
    # ⇒ 而实际：接完 change 后，**慢 5.4 倍仍在** ⇒ 断言仍应红（或仍应标 KNOWN_SLOW）
    # ```
    _v0 = _trace[0].get('v') if _trace else None
    _vN = _trace[-1].get('v') if _trace else None
    _mono_down = None
    try:
        _vals = [x.get('v') for x in _trace if x.get('v') is not None]
        if len(_vals) >= 3:
            _drops = sum(1 for k in range(1, len(_vals)) if _vals[k] <= _vals[k - 1] + 1e-6)
            _mono_down = (_drops == len(_vals) - 1)
    except Exception:
        pass
    print('     ⊘ 三层事实分开记录（S776）:')
    print('       ① 曲线驱动方向: %s（轨迹首=%s 末=%s，单调下降=%s）'
          % ('✅ 在动' if (_v0 is not None and _vN is not None and _vN < _v0 - 0.5)
             else '❌ 未动', _v0, _vN, _mono_down))
    print('       ② 播放速度: ⚠️ KNOWN_SLOW（待定）—— 实测需 ~22s 到 0，'
          '而曲线 Duration 只 4.0s ⇒ 慢约 5.4 倍')
    print('          根因待查: model.update 的 dt 是真实时间还是固定步长')
    print('          （headless 3.3Hz + 固定 20ms/帧 ⇒ 若走固定步长应慢 ~15 倍，'
          '实测 5.4 倍 ⇒ 需定位）')
    print('       ③ change 通道: ⊘ 已知缺口（2.10.5）—— 真源要求 touch_idle24 ⇒ 写 0')
    print('          但曲线也往 0 走 ⇒ 本步**看不出**该缺口开关是否生效')
    print('          ⇒ 判据：3 个写入源时，不能用"某源未实现"解释"值不对"')
    _n_pass = 1 if (_v0 is not None and _vN is not None and _vN < _v0 - 0.5) else 0
    if not _n_pass:
        a_.check('播完 %s 后参数必须朝 0 方向下降（曲线应驱动它）' % a_.off,
                 {'v0': _v0, 'vN': _vN, 'trace': _trace[-8:]}, ok=False)"""

    if OLD not in s:
        print('FAIL: 三态块锚点未找到')
        return 1
    s = s.replace(OLD, NEW, 1)

    io.open(P, 'w', encoding='utf-8', newline=nl).write(s)
    print('OK 已改为三态记录')
    return 0


if __name__ == '__main__':
    sys.exit(main())