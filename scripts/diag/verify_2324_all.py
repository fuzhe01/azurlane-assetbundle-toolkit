"""三区 circle 点击验证：每区**独立子进程**（规避 CDP 连续开页崩溃）。

## 为什么必须独立进程（实测）
```
同一进程内连续 open_page/release_page 三次：
  第1次 常崩（切 tab 后 5-8s ConnectionResetError）
  第2次 有时成功
  第3次 又崩
单独跑一个区（新进程）：
  TouchDrag24  PASS 一 次就过
⇒ 是 CDP 会话/Socket 复用的问题，不是产品问题
```

## 做法
本脚本只做**编排**：对每个区起一个 `verify_one_zone.py` 子进程，
收集退出码与输出，最后汇总。
"""
import json
import os
import subprocess
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ZONES = [('TouchDrag23', 'touch_drag23'),
         ('TouchDrag24', 'touch_drag24'),
         ('TouchDrag25', 'touch_drag25')]

ONE = os.path.join(R, 'scripts', 'diag', 'verify_one_zone.py')


def kill_debug_browsers():
    try:
        ps = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
             "Where-Object { $_.CommandLine -match 'remote-debugging' } | "
             "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
            capture_output=True, timeout=60)
        return ps.returncode == 0
    except Exception:
        return False


def cleanup_profiles():
    import shutil
    base = os.path.join(R, '.diag')
    if not os.path.isdir(base):
        return
    for d in os.listdir(base):
        if d.startswith('one_'):
            shutil.rmtree(os.path.join(base, d), ignore_errors=True)


results = []
for draw, pid in ZONES:
    print('\n' + '=' * 64)
    print('>>> %s' % draw)
    kill_debug_browsers()
    cleanup_profiles()
    time.sleep(3)
    try:
        r = subprocess.run([sys.executable, ONE, draw, pid],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=300)
        out = (r.stdout or '').strip()
        print(out)
        if r.stderr and r.stderr.strip():
            print('  [stderr]', r.stderr.strip()[:150])
        verdict = 'PASS' if r.returncode == 0 else ('SKIP' if r.returncode == 2 else 'FAIL')
        # 从输出里抽判据行
        note = ''
        for line in out.split('\n'):
            if '判据:' in line or 'RESULT:' in line:
                note = line.strip()[:110]
        results.append((draw, verdict, note))
    except subprocess.TimeoutExpired:
        print('  ❌ 超时')
        results.append((draw, 'TIMEOUT', ''))
    except Exception as e:
        print('  ❌', type(e).__name__, str(e)[:80])
        results.append((draw, 'ERR', type(e).__name__))

kill_debug_browsers()
cleanup_profiles()

print('\n' + '=' * 64)
print('汇总：')
for d, v, note in results:
    print('  %-14s %-8s %s' % (d, v, note))
ok = all(v == 'PASS' for _, v, _ in results) and len(results) == 3
print()
print('✅ 三区全部通过' if ok else '❌ 未全部通过')
sys.exit(0 if ok else 1)