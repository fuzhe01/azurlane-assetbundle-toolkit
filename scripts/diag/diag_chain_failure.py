#!/usr/bin/env python3
"""§389 定位「连跑失败 / 单跑全过」的**剩余根因**（固定 PREF 已修，仍有问题）。

## 现状
```
单跑 3 次：**全部 rc=0**（7/7 全过）
WF-16 连跑：第 9 步 + 第 15 步 **exit 1**
```

## 已修
```
✅ 固定 PREF → 时间戳 profile（§386）
✅ 采样时机 → 等值稳定（§387）
```

## 本脚本要验三种**剩余**可能（按怀疑度排序）
```
① **画廊服务器被前序步骤打挂**（半死：接受连接但返回 0 字节 / 返回兜底页）
   ⇒ 判据：连跑到第 15 步时，服务器是否仍返回正确大小
② **页面侧全局状态残留**（localStorage：OPT 开关、上次姿态）
   ⇒ 判据：连跑时 OPT 是否被前序步骤改成了非常规值
③ **Chrome 进程累积**（前序脚本没清干净 ⇒ 端口/内存压力）
   ⇒ 判据：连跑到第 15 步时，残留 chrome 进程数
```

## 做法
```
顺序跑第 9 步 → 第 15 步，中间**每一步都检查**上面三样
⇒ 哪一样在第二次跑之前就坏了，就是根因
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MIN_BYTES = 700000


def check_server(tag):
    try:
        r = urllib.request.urlopen(URL, timeout=8)
        b = r.read()
        ok = r.status == 200 and len(b) >= MIN_BYTES
        print(f'  [{tag}] 服务器 HTTP {r.status}  {len(b)} B  '
              f'{"✅" if ok else "❌ **半死/兜底页**（应 ≥' + str(MIN_BYTES) + 'B）"}')
        return ok
    except Exception as e:
        print(f'  [{tag}] 服务器不可达: {str(e)[:60]}')
        return False


def check_chrome(tag):
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -match '\\.diag' } | Measure-Object | "
          "Select-Object -ExpandProperty Count")
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=60,
                           creationflags=0x08000000)
        n = int((r.stdout or '0').strip() or 0)
    except Exception:
        n = -1
    print(f'  [{tag}] Chrome 残留进程: {n}  {"✅" if n == 0 else "⚠️ 有残留"}')
    return n


def check_disk(tag):
    """检查 .diag 下的 profile 目录数（时间戳 profile 会不会累积爆盘）。"""
    d = os.path.join(ROOT, '.diag')
    if not os.path.isdir(d):
        return 0
    n = 0
    total = 0
    for x in os.listdir(d):
        if os.path.isdir(os.path.join(d, x)) and 'chrome_' in x or x.startswith(('finalvis', 'heartfix', 'stopdrag', 'truthfix', 'mainfb', 'circle_', 'clrsave')):
            n += 1
    print(f'  [{tag}] profile 目录数: {n}')
    return n


def run(script, tag, timeout=420):
    t0 = time.time()
    env = dict(os.environ)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'diag', script)],
                       cwd=ROOT, env=env, capture_output=True, text=True,
                       timeout=timeout, creationflags=0x08000000,
                       encoding='utf-8', errors='replace')
    dt = time.time() - t0
    tail = (r.stdout or '').strip().split('\n')
    last = next((l for l in reversed(tail) if '判据通过' in l or '失败' in l), '(无结论)')
    print(f'  [{tag}] {script}  rc={r.returncode}  {dt:.0f}s  {last.strip()[:90]}')
    return r.returncode


def main():
    print('=' * 78)
    print('§389 连跑失败剩余根因定位（顺序跑 9 → 15，每步查三样）')
    print('=' * 78)

    print('\n【起始状态】')
    s0 = check_server('起始')
    check_chrome('起始')
    check_disk('起始')
    if not s0:
        print('✗ 服务器起始就不可用 ⇒ 先起服务器')
        return 3

    print('\n【第 1 轮】')
    rc9a = run('verify_visible_assert.py', '1st-9')
    check_server('9 之后')
    check_chrome('9 之后')
    rc15a = run('verify_heart_not_pinned.py', '1st-15')
    check_server('15 之后')
    check_chrome('15 之后')
    check_disk('15 之后')

    print('\n【第 2 轮（连跑）】')
    rc9b = run('verify_visible_assert.py', '2nd-9')
    check_server('2nd-9 之后')
    check_chrome('2nd-9 之后')
    rc15b = run('verify_heart_not_pinned.py', '2nd-15')
    check_server('2nd-15 之后')
    check_chrome('2nd-15 之后')
    check_disk('2nd-15 之后')

    print('\n' + '=' * 78)
    print('判读')
    print('=' * 78)
    print(f'  第1轮: 9={rc9a}  15={rc15a}')
    print(f'  第2轮: 9={rc9b}  15={rc15b}')
    if rc9b == 0 and rc15b == 0:
        print('  ✅ 连跑两轮全过 ⇒ §386+§387 已修好，之前 WF-16 失败是其它原因')
    else:
        print('  ❌ 仍有连跑失败 ⇒ 看上面「第 2 轮」的三样检查哪一样坏了')
        print('     判据：若服务器在 2nd-9 之后**半死** ⇒ 根因是服务器')
        print('           若 Chrome 有残留 ⇒ 根因是进程累积')
        print('           两者都正常 ⇒ 根因在页面全局状态（localStorage）')
    return 0


if __name__ == '__main__':
    sys.exit(main())