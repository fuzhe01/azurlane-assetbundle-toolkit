#!/usr/bin/env python3
"""S521 直接测「单个 Chrome 实例的真实 CPU」——用进程 CPU 时间差，不用 Get-Counter。

## 为什么 Get-Counter 一直返回 0%
```
`Get-Counter '\\Processor(_Total)\\% Processor Time'` 在 PowerShell 非交互下常取不到样本
   ⇒ 返回 0 或超时 ⇒ 我的 CPU 判据一直是假绿（0%）
⇒ 改用**进程 CPU 时间差**：两次采样 chrome 进程树的 (CPU总秒数 / 墙钟) / 核数
   ⇒ 这是可靠且不依赖计数器服务的算法
```
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'


def chrome_cpu_seconds():
    """返回 .diag Chrome 进程树的 CPU 总秒数。"""
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "(Get-CimInstance Win32_Process -Filter "
          "\"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -match '\\.diag' } | "
          "Measure-Object -Property KernelModeTime,UserModeTime -Sum | "
          "ForEach-Object { $_.Sum }) | Out-String")
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        vals = [x for x in (r.stdout or '').replace('\n', ' ').split()
                 if x.strip().isdigit()]
        if vals:
            return sum(int(v) for v in vals) / 1e7   # 100ns 单位 → 秒
    except Exception:
        pass
    return None


def main():
    import chrome_tree as CT
    import paths as P

    print('=' * 84)
    print('S521 单个 Chrome 实例的真实 CPU（进程时间差法）')
    print('=' * 84)

    cores = (subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                             '(Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors'],
                            capture_output=True, text=True, creationflags=0x08000000).stdout or '').strip()
    print('  逻辑核心数: %s' % cores)

    pref = os.path.join(ROOT, '.diag', 's521_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=11200', '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # 等它真正开始渲染（加载模型需要几秒）
    print('  等待页面渲染（8s）...')
    time.sleep(8)

    c0 = chrome_cpu_seconds()
    n0 = CT._diag_chrome_count()
    t0 = time.time()
    time.sleep(10)
    c1 = chrome_cpu_seconds()
    t1 = time.time()

    print('')
    print('  进程数: %d' % n0)
    print('  CPU 秒数: %.2f → %.2f' % (c0 or -1, c1 or -1))
    if c0 is not None and c1 is not None:
        d_cpu = c1 - c0
        d_wall = t1 - t0
        # 单核占用率 = CPU秒 / 墙钟；占整机 = 再除以核数
        one_core_pct = (d_cpu / d_wall) * 100
        total_pct = one_core_pct / max(1, int(cores or 1))
        print('  采样窗口: %.1fs' % d_wall)
        print('  ⇒ 单核占用 %.1f%%（相当于 %d 核中的 1 核）' % (one_core_pct, int(cores or 1)))
        print('  ⇒ 整机占比 %.1f%%' % total_pct)
        print('')
        print('=' * 84)
        if d_cpu / d_wall > 2.0:
            print('❌ 单实例已吃 >2 核 ⇒ **必须限制同时运行的实例数=1**，')
            print('   且长跑要按步 sleep 让出 CPU')
        elif d_cpu / d_wall > 0.8:
            print('⚠️ 单实例约 1 核 ⇒ 2 个实例就 2 核；24 核机器可容忍，')
            print('   但若用户机器核数少（4~8 核）就会被感知为卡顿 ⇒ 建议实例数=1')
        else:
            print('✅ 单实例 < 1 核 ⇒ 配额 20 进程（≈1 实例）足够安全')
        print('=' * 84)

    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(3)
    CT._purge_all_diag()
    time.sleep(1)
    print('  结束残留: %d' % CT._diag_chrome_count())
    return 0


if __name__ == '__main__':
    sys.exit(main())