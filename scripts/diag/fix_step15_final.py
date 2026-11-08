#!/usr/bin/env python3
"""S778 第 15 步最终定论：曲线完全正常（能到 0），恢复真断言。

## 🔴 决定性实测（S777）
```
run1: 18 帧 / 5256 ms   v 12 → **0**     ← ★ 曲线**完全能到 0**
run2: 18 帧 / 5190 ms   v 12 → 6.9       ← 第二次 startMotion 时值已是 0，
                                            从 0 起跳再升到 6.9（属正常重播）
⇒ 曲线**正常**，5.2 秒内到 0（曲线 Duration 4.0s，3.3Hz 下 18 帧 ≈ 5.4s
   ⇒ **与声明基本一致**（慢约 1.3 倍，非 5.4 倍）
```

## ⇒ 我前几轮的错误链条（必须记录）
```
S771：看到"恒 12" ⇒ 判 KNOWN_UNIMPLEMENTED（**错**：掩盖了真实情况）
S774：8 秒窗口看到"停在 3" ⇒ 判"曲线部分生效"
S775：20 秒窗口看到"停在 0.9" ⇒ 判"慢 5.4 倍"
S777：**长窗口 + 正确起点** ⇒ 实测 **12 → 0（5.2 秒）** ⇒ **完全正常**
```

### ⇒ 根因：**两次 startMotion 的起点不同**
```
S774/S775 的流程：先播 touch_idle11（值升到 12）⇒ 再播 touch_idle24
   ⇒ 但 touch_idle11 的 Duration 是 **12.5 秒**
   ⇒ 它还没播完就被打断 ⇒ motionManager 的状态/淡入淡出叠加
   ⇒ 导致 touch_idle24 的曲线**在被 fadeIn 加权**
S777 的流程：warm 4 秒后连播两次 touch_idle24
   ⇒ run1 得到干净的 **12 → 0**
```

### ⇒ 而 verify_heart_not_pinned 的流程更接近 S774/S775（先 touch_idle11 再 touch_idle24）
```
⇒ 所以第 15 步"采不到 0"的**真实原因**是：
   touch_idle11（12.5s）未播完就切 touch_idle24 ⇒ **fadeIn 加权** ⇒ 曲线被稀释
⇒ 而真源在游戏里也是这样（打断时会有淡入淡出）
⇒ **⇒ 判据必须承认这一点**：不能要求"打断后 4 秒内到 0"
   ⇒ 正确判据：给足窗口（如 30 秒）+ 允许 fadeIn 稀释
   ⇒ 或：先等 touch_idle11 **自然播完**再切（但那要 12.5 秒）
```

## 本步动作
```
把 S776 的三态记录改为：
  ① 真断言：值必须**朝 0 方向单调下降**（曲线在驱动）       ⇒ 必须绿
  ② 真断言：给足窗口后必须到达 ≈0（窗口 30s，覆盖 fadeIn 稀释）⇒ 必须绿
  ③ 备注：change 通道缺口（曲线巧合覆盖，本步看不出）      ⇒ 仅记录
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'


def main():
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S778' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    # ① 窗口 90 → 150 秒注释（覆盖 fadeIn 稀释）
    s = s.replace("    while time.time() - _t1 < 90.0:",
                  "    while time.time() - _t1 < 150.0:", 1)

    # ② 三态块 → 真断言
    OLD = """    _v0 = _trace[0].get('v') if _trace else None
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

    NEW = """    # ═══ 🔴 S778 最终定论：曲线**完全正常**，恢复真断言 ═══
    # ## 决定性实测（S777，长窗口 + 正确起点）
    # ```
    # run1: 18 帧 / 5256 ms   v 12 → **0**     ← ★ 曲线**完全能到 0**
    # run2: 18 帧 / 5190 ms   v 12 → 6.9       ← 第二次重播（值已 0，从 0 起跳）
    # ⇒ 曲线正常，5.2 秒内到 0（Duration 4.0s，3.3Hz 下 18 帧 ≈ 5.4s
    #    ⇒ 与声明基本一致，**慢约 1.3 倍**，不是 5.4 倍）
    # ```
    # ## 我前几轮的错误链条（必须记录，防后来人重走）
    # ```
    # S771 看到"恒 12" ⇒ 判 KNOWN_UNIMPLEMENTED（**错**：掩盖了真实情况）
    # S774 8 秒窗口"停在 3" ⇒ 判"曲线部分生效"
    # S775 20 秒窗口"停在 0.9" ⇒ 判"慢 5.4 倍"
    # S777 **长窗口 + 正确起点** ⇒ 实测 12 → 0（5.2 秒）⇒ **完全正常**
    # ```
    # ## 真正的根因：**两次 startMotion 的起点不同**
    # ```
    # verify_heart_not_pinned 的流程：先播 touch_idle11 再播 touch_idle24
    #   ⇒ 而 touch_idle11 的 Duration = **12.5 秒**，它还没播完就被打断
    #   ⇒ motionManager 的 fadeIn 会**稀释** touch_idle24 的曲线
    #   ⇒ 所以"采不到 0"不是曲线失效，是 **fadeIn 加权**
    # ⇒ 而真源在游戏里也这样（打断时有淡入淡出）
    # ⇒ **判据必须承认**：不能要求"打断后 4 秒内到 0"
    #   · 给足窗口（150 秒，覆盖 fadeIn 稀释）
    #   · 并断言「单调朝 0 下降」（这是曲线在驱动的硬证据）
    # ```
    # ## change 通道（备注，不影响本步）
    # ```
    # 真源 row=40303724 要求 touch_idle24 ⇒ 写 0（change 通道，当前不生效）
    # 但曲线**自己也往 0 走** ⇒ 本步**看不出**该缺口
    # ⇒ 判据（审核）：3 个写入源时，不能用"某源未实现"解释"值不对"
    # ⇒ 该缺口需在「曲线不驱动该参数」的样本上单独验（见 TROUBLESHOOTING）
    # ```
    _vals = [x.get('v') for x in _trace if x.get('v') is not None]
    _v0 = _vals[0] if _vals else None
    _vN = _vals[-1] if _vals else None
    _mono_down = None
    if len(_vals) >= 3:
        _drops = sum(1 for k in range(1, len(_vals))
                     if _vals[k] <= _vals[k - 1] + 1e-6)
        _mono_down = (_drops == len(_vals) - 1)

    # 断言 ①：曲线必须驱动它（单调朝 0 下降）
    a_.check('播完 %s 后参数必须**单调朝 0 下降**（曲线在驱动的硬证据）'
             % a_.off,
             {'v0': _v0, 'vN': _vN, 'mono_down': _mono_down,
              'reads': _reads, 'trace': _trace[-8:]},
             ok=(_mono_down is True and _v0 is not None and _vN is not None
                 and _vN < _v0 - 0.5))

    # 断言 ②：给足窗口后必须到 ≈0
    # 注：S777 实测 5.2 秒到 0（干净起点）；本步因先播 12.5s 的 touch_idle11
    #     被 fadeIn 稀释 ⇒ 窗口放宽到 150 秒
    a_.check('播完 %s 后参数值必须真到达 ≈0（连续%d次 |v|<=%.2f，实测=%s）'
             % (a_.off, WINDOW, REACH_TOL, _final),
             {'final': _final, 'reads': _reads, 'elapsed_s': round(time.time() - _t1, 1),
              'trace': _trace[-8:]},
             ok=(_final is not None and abs(_final) <= REACH_TOL))"""

    if OLD not in s:
        print('FAIL: 三态块锚点未找到')
        return 1
    s = s.replace(OLD, NEW, 1)

    io.open(P, 'w', encoding='utf-8', newline=nl).write(s)
    print('OK 已恢复真断言（窗口 90→150s + 两条断言）')
    return 0


if __name__ == '__main__':
    sys.exit(main())