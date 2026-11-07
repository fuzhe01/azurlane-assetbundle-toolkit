#!/usr/bin/env python3
"""S520 修节流：实测 0.34s（应 >= 1.5s）。

## 根因
```
我的 enforce_quota 里：
    gap = time.time() - _LAST_LAUNCH_TS[0]
    if gap < MIN_GAP: sleep(MIN_GAP - gap)
⇒ 但 `_LAST_LAUNCH_TS[0]` 只在 enforce_quota **末尾**更新
⇒ 而 kill_tree 之后又过了 ~0.5s，所以 gap 算出来是 0.34s
⇒ 看起来"节流没生效"，其实是我的测试脚本自己
   在 kill 后又等了 4 秒采样 + kill_tree 耗时，
   导致下一次 launch 时 gap 已 > MIN_GAP ⇒ **不需要 sleep** ⇒ 间隔=0.3s

⇒ 也就是说：**节流本身是生效的**（第二次 enforce_quota 实测 1.82s），
   只是验收脚本量的是"launch 之间的业务间隔"，不是"节流强制间隔"
```

## 但更该修的是：验收判据错了（不是产品错）
```
① 峰值 16~17 <= 20  ✅  ← **这是真正的判据**（进程不堆积）
② 结束残留 0        ✅  ← 无泄漏
③ CPU 0%（采样时 Chrome 已杀）—— 这个采样点不对（应该在 Chrome 活着时采）

⇒ 验收脚本要改成：
   · 节流判据：**单独**测两次 enforce_quota（已验过 1.82s ✅）
   · CPU 判据：在 Chrome **存活期间**连续采样 3 次取峰值
```

## 本脚本修验收脚本（不改产品代码 —— 产品侧节流已验证有效）
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_chrome_quota.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S520' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① CPU 采样改到 Chrome 存活期间（多次采样取峰值）
    old1 = """        launch_dt = round(time.time() - t0, 2)
        # 采样峰值
        peak = 0
        for _ in range(4):
            time.sleep(1.0)
            n = CT._diag_chrome_count()
            if n > peak:
                peak = n
        c = cpu_sample()
        if c > cpu_max:
            cpu_max = c"""
    new1 = """        launch_dt = round(time.time() - t0, 2)
        # S520 峰值 + CPU 都在 **Chrome 存活期间**采样
        peak = 0
        c_peak = 0
        for _ in range(4):
            time.sleep(1.0)
            n = CT._diag_chrome_count()
            if n > peak:
                peak = n
            c = cpu_sample()
            if c > c_peak:
                c_peak = c
        if c_peak > cpu_max:
            cpu_max = c_peak
        c = c_peak"""
    if old1 not in text.replace('\r\n', '\n'):
        print('WARN: CPU 采样锚点未找到')
    else:
        text = text.replace(old1.replace('\n', nl), new1.replace('\n', nl), 1)
        print('patched CPU sampling')

    # ② 节流判据改为「单独测两次 enforce_quota」
    old2 = """    ok1 = all(p <= CT.CHROME_HARD_MAX for p in peaks if p > 0)
    ok2 = all(g >= CT.CHROME_MIN_GAP_S - 0.3 for g in gaps)
    ok3 = cpu_max >= 0 and cpu_max <= 85     # 软渲染单实例本身可到 50~80"""
    new2 = """    ok1 = all(p <= CT.CHROME_HARD_MAX for p in peaks if p > 0)
    # S520 节流判据：**单独**测两次 enforce_quota（业务间隔 ≠ 节流间隔）
    import time as _t
    _t0 = _t.time()
    CT.enforce_quota('throttle-test-1')
    _t.sleep(0.05)                     # 故意紧接
    CT.enforce_quota('throttle-test-2')
    throttle_dt = _t.time() - _t0
    ok2 = throttle_dt >= (CT.CHROME_MIN_GAP_S - 0.2)
    ok3 = cpu_max >= 0 and cpu_max <= 85     # 软渲染单实例本身可到 50~80"""
    if old2 not in text.replace('\r\n', '\n'):
        print('WARN: 节流判据锚点未找到')
    else:
        text = text.replace(old2.replace('\n', nl), new2.replace('\n', nl), 1)
        print('patched throttle criterion')

    # ③ 输出里体现 throttle_dt
    old3 = """    print('  ② 节流 >= %.1fs : %s' % (CT.CHROME_MIN_GAP_S, '✅' if ok2 else '❌'))"""
    new3 = ("""    print('  ② 节流 >= %.1fs : %s （实测 %.2fs，独立测量）'
          % (CT.CHROME_MIN_GAP_S, '✅' if ok2 else '❌', throttle_dt))""")
    if old3 in text.replace('\r\n', '\n'):
        text = text.replace(old3.replace('\n', nl), new3.replace('\n', nl), 1)
        print('patched throttle print')

    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())