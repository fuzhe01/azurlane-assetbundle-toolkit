#!/usr/bin/env python3
"""S526 验收 S525 的三条硬伤修法（含阴性对照）。

## 判据（四条，缺一不可）
```
① HARD_MAX 现在是 36（= 2 实例）
② 两级上限都存在：CHROME_HARD_MAX(36) / CHROME_SYSTEM_MAX(45)
③ **超时必须抛错**（阴性对照：把 SYSTEM_MAX 设成极小值 1，必然超限
   ⇒ 必须 raise，而不是静默放行）★ 这是最关键的一条
④ 节流仍生效（独立测两次 enforce_quota >= 1.5s）
```
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')


def main():
    import chrome_tree as CT

    print('=' * 84)
    print('S526 S525 三条硬伤修法验收')
    print('=' * 84)

    ok1 = (CT.CHROME_HARD_MAX == 36)
    ok2 = hasattr(CT, 'CHROME_SYSTEM_MAX') and CT.CHROME_SYSTEM_MAX == 45
    print('  ① HARD_MAX = %d（应 36）: %s' % (CT.CHROME_HARD_MAX, '✅' if ok1 else '❌'))
    print('  ② SYSTEM_MAX = %s（应 45）: %s'
          % (getattr(CT, 'CHROME_SYSTEM_MAX', 'N/A'), '✅' if ok2 else '❌'))

    # 节流
    t0 = time.time()
    CT.enforce_quota('t1')
    time.sleep(0.05)
    CT.enforce_quota('t2')
    throttle_dt = time.time() - t0
    ok4 = throttle_dt >= (CT.CHROME_MIN_GAP_S - 0.2)
    print('  ④ 节流实测 %.2fs（应 >= %.1fs）: %s'
          % (throttle_dt, CT.CHROME_MIN_GAP_S, '✅' if ok4 else '❌'))

    # ③ 阴性对照：把 SYSTEM_MAX 压到 1，必然超限 ⇒ 必须 raise
    print('')
    print('  ③ 阴性对照：SYSTEM_MAX 压到 1（必然超限）⇒ 必须 raise 而非静默放行')
    saved_sys = CT.CHROME_SYSTEM_MAX
    saved_wait = CT.CHROME_WAIT_S
    saved_strict = CT.CHROME_STRICT
    CT.CHROME_SYSTEM_MAX = 1
    CT.CHROME_WAIT_S = 4.0      # 缩短等待，避免测试太久
    CT.CHROME_STRICT = True
    raised = False
    msg = ''
    try:
        CT.enforce_quota('negctl')
    except RuntimeError as e:
        raised = True
        msg = str(e)[:160]
    except Exception as e:
        raised = 'other:' + str(e)[:80]
    finally:
        CT.CHROME_SYSTEM_MAX = saved_sys
        CT.CHROME_WAIT_S = saved_wait
        CT.CHROME_STRICT = saved_strict

    print('     抛错: %s' % ('✅ 是' if raised is True else '❌ %s' % raised))
    if msg:
        print('     消息: %s' % msg)

    print('')
    print('=' * 84)
    ok3 = (raised is True)
    allok = ok1 and ok2 and ok3 and ok4
    print('  ① HARD_MAX=36      : %s' % ('✅' if ok1 else '❌'))
    print('  ② 两级上限存在      : %s' % ('✅' if ok2 else '❌'))
    print('  ③ 超时**抛错**      : %s  ← 最关键（原为静默放行）'
          % ('✅' if ok3 else '❌'))
    print('  ④ 节流生效          : %s' % ('✅' if ok4 else '❌'))
    print('')
    print('⇒ %s' % ('✅ S525 三条硬伤全部修好' if allok else '❌ 仍有未修项'))
    print('=' * 84)
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())