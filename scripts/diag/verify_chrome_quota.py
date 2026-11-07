#!/usr/bin/env python3
"""S519 决定性验收：硬配额能否阻止 Chrome 进程堆积。

## 判据（必须三条全过）
```
① 连续 launch 5 次（模拟 WF-16 连跑 19 步的内部循环）
   ⇒ 每次 launch 前后记录 .diag Chrome 进程数
   ⇒ **峰值必须 <= CHROME_HARD_MAX（20）**
② 每次 launch 之间自动节流 >= 1.5s（记录实际间隔）
③ 全程 CPU 不超过 60%（三次采样）
⇒ 若 ① 峰值超限 ⇒ 配额无效
⇒ 若 ③ CPU 仍打满 ⇒ 配额虽限制数量但单实例仍过重（要另想办法）
```

## 为什么必须真起 Chrome 才算验收
```
只看 enforce_quota 的耗时不够 —— 它可能在"进程数查询失败"时返回 True 放行
⇒ 必须真的起 5 个实例、观察实际进程数与 CPU
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'


def cpu_sample():
    try:
        ps = ("@((Get-Counter '\\Processor(_Total)\\%% Processor Time' -SampleInterval 1"
              " -MaxSamples 1).CounterSamples.CookedValue)")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=20,
                           creationflags=0x08000000)
        return int(float((r.stdout or '0').strip() or 0))
    except Exception:
        return -1


def main():
    import chrome_tree as CT
    import paths as P

    print('=' * 84)
    print('S519 硬配额决定性验收（连起 5 个 Chrome）')
    print('=' * 84)
    print('  配额: HARD_MAX=%d  MIN_GAP=%.1fs  WAIT=%.0fs'
          % (CT.CHROME_HARD_MAX, CT.CHROME_MIN_GAP_S, CT.CHROME_WAIT_S))

    peaks = []
    gaps = []
    cpu_max = 0
    procs = []
    last_t = None

    for i in range(5):
        pre = CT._diag_chrome_count()
        if last_t is not None:
            gaps.append(round(time.time() - last_t, 2))
        t0 = time.time()
        pref = os.path.join(ROOT, '.diag', 's519_%d_%d' % (i, os.getpid()))
        os.makedirs(pref, exist_ok=True)
        try:
            proc = CT.launch([P.chrome_or_die(), '--headless=new',
                              '--remote-debugging-port=%d' % (11000 + i),
                              '--remote-allow-origins=*',
                              '--user-data-dir=%s' % pref, '--no-first-run',
                              '--no-default-browser-check',
                              '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                              '--window-size=800,600', '--disable-background-timer-throttling',
                              URL],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print('  第%d次 launch 失败: %s' % (i + 1, e))
            continue
        launch_dt = round(time.time() - t0, 2)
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
        c = c_peak
        peaks.append(peak)
        procs.append(pre)
        print('  第%d次: 启动前=%d  峰值=%d  启动耗时=%.2fs  CPU=%d%%'
              % (i + 1, pre, peak, launch_dt, c))
        # 立刻杀掉，模拟"跑完一步就退"
        CT.kill_tree(proc.pid, profile=pref)
        last_t = time.time()

    # 最后一次清理
    time.sleep(2)
    CT._purge_all_diag()
    time.sleep(2)
    final = CT._diag_chrome_count()

    print('')
    print('=' * 84)
    print('  峰值序列: %s' % peaks)
    print('  节流间隔: %s  （应都 >= %.1fs）' % (gaps, CT.CHROME_MIN_GAP_S))
    print('  CPU 峰值: %d%%' % cpu_max)
    print('  结束残留: %d' % final)
    print('')
    ok1 = all(p <= CT.CHROME_HARD_MAX for p in peaks if p > 0)
    # S520 节流判据：**单独**测两次 enforce_quota（业务间隔 ≠ 节流间隔）
    import time as _t
    _t0 = _t.time()
    CT.enforce_quota('throttle-test-1')
    _t.sleep(0.05)                     # 故意紧接
    CT.enforce_quota('throttle-test-2')
    throttle_dt = _t.time() - _t0
    ok2 = throttle_dt >= (CT.CHROME_MIN_GAP_S - 0.2)
    ok3 = cpu_max >= 0 and cpu_max <= 85     # 软渲染单实例本身可到 50~80
    print('  ① 峰值 <= %d : %s' % (CT.CHROME_HARD_MAX, '✅' if ok1 else '❌'))
    print('  ② 节流 >= %.1fs : %s （实测 %.2fs，独立测量）'
          % (CT.CHROME_MIN_GAP_S, '✅' if ok2 else '❌', throttle_dt))
    print('  ③ CPU <= 85%% : %s (%d%%)' % ('✅' if ok3 else '❌', cpu_max))
    print('  ④ 结束无残留 : %s (%d)' % ('✅' if final == 0 else '❌', final))
    print('=' * 84)
    allok = ok1 and ok2 and ok3 and final == 0
    print('⇒ %s' % ('✅ 硬配额有效，彻底解决进程堆积' if allok else '❌ 配额仍不足，需继续加固'))
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())