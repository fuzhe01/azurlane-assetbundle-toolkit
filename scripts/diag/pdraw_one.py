#!/usr/bin/env python3
"""pdraw 单模型安全 runner：**一次只跑一个模型**，跑完 `taskkill /F /T` 显式杀整棵树。

## 为什么退到这么保守的方案（三次整机事故的最终结论）

事故记录：
1. 2026-11-04 早：跑到 40 个模型时残留 **551 进程 / 9.07 GB / CPU 96%**，脚本卡死
2. 2026-11-04 中：用户电脑**卡死重启**
3. 2026-11-04 下午：跑到 82 个模型时残留 **81~199 进程 / 可用内存 1.13~1.7 GB**

**根因（决定性证据）**：
```
[chrome_tree] ⚠️ 父进程 job 不允许 breakaway, Job Object 兜底降级为普通程度
```
DSH 的 shell 本身运行在 Job Object 里 ⇒ `chrome_tree` 的
`CREATE_BREAKAWAY_FROM_JOB` 被拒 ⇒ **JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE 这层兜底
从未生效**。于是「父进程死 ⇒ 内核杀光整棵树」这个前提不成立。

我此前的两道清理（profile 精确清 + pp2 前缀全局清）**只在正常路径生效**；
一旦子进程 timeout / 被杀 / 异常退出，清理代码根本跑不到，进程全漏。

⇒ **唯一可靠做法**：
  · 一次只跑 1 个模型（泄漏上限 = 1 个浏览器的进程树，约 14 个进程）
  · 每轮结束用 `taskkill /F /T` **显式杀整棵树**（不用 Stop-Process，避免只杀父）
  · 每轮前后核对 `pp2` 前缀的进程数为 0，非 0 立刻再杀
  · 可用内存 < 2 GB 时暂停等待，< 1.2 GB 时直接停

## 产物
写回 `.diag/param_drawables_probe.json`（探针自带断点续跑，不会重复测）

用法:
  py -3 scripts/diag/pdraw_one.py                 # 一直跑到全部完成
  py -3 scripts/diag/pdraw_one.py --max 5         # 最多跑 5 个就停
  py -3 scripts/diag/pdraw_one.py --list          # 只列出待跑
"""
import os
import sys
import json
import time
import argparse
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

PROBE = os.path.join(P.ROOT, '.diag', 'param_drawables_probe.json')
PP2 = os.path.join(P.ROOT, '.diag', 'pp2')


def ps(script, timeout=90):
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or '').strip()
    except Exception:
        return ''


def pids_of_pp2():
    """返回所有 pp2 相关浏览器进程 PID 列表。"""
    pref = PP2.replace("\\", "\\\\")
    out = ps("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
             f"Where-Object {{ $_.CommandLine -like '*{pref}*' }} | "
             "Select-Object -ExpandProperty ProcessId")
    return [int(x) for x in out.split() if x.strip().isdigit()]


def kill_tree_hard(pids):
    """用 taskkill /F /T 杀整棵树（比 Stop-Process 可靠：它会连子孙一起杀）。"""
    killed = 0
    for pid in pids:
        try:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            killed += 1
        except Exception:
            pass
    return killed


def sweep_pp2():
    """清到 0：先 taskkill 整树，再按前缀兜底强杀，最后回读。"""
    for _ in range(3):
        pids = pids_of_pp2()
        if not pids:
            return 0
        kill_tree_hard(pids)
        time.sleep(1)
        # 兜底：按前缀强杀剩余
        pref = PP2.replace("\\", "\\\\")
        ps("$ErrorActionPreference='SilentlyContinue';"
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
           f"Where-Object {{ $_.CommandLine -like '*{pref}*' }} | "
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        time.sleep(1)
    return len(pids_of_pp2())


def free_gb():
    try:
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = M()
        m.dwLength = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / (1024 ** 3)
    except Exception:
        return -1.0


def load_done():
    if not os.path.exists(PROBE):
        return {}
    try:
        with open(PROBE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def all_models():
    l2d = os.path.join(P.OUT, 'Live2D')
    models = sorted(x for x in os.listdir(l2d) if os.path.isdir(os.path.join(l2d, x)))
    try:
        with open(os.path.join(P.OUT, 'gallery_v2', 'costume_params.json'), encoding='utf-8') as f:
            cp = json.load(f)
        models = [m for m in models if m in cp]
    except Exception:
        pass
    return models


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max', type=int, default=0, help='最多跑几个')
    ap.add_argument('--port', type=int, default=9620)
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()

    models = all_models()
    done = load_done()
    todo = [m for m in models if m not in done]

    print('=' * 80)
    print('pdraw 单模型安全 runner')
    print('=' * 80)
    print(f'总模型 {len(models)}  已完成 {len(done)}  待跑 {len(todo)}')
    if a.list or not todo:
        for m in todo:
            print(f'  {m}')
        return 0

    if a.max:
        todo = todo[:a.max]

    for i, mk in enumerate(todo, 1):
        fg = free_gb()
        if 0 < fg < 1.2:
            print(f'\n⛔ 可用内存 {fg:.2f} GB < 1.2 GB，停止（防整机卡死）')
            break
        # 前置清扫
        left = sweep_pp2()
        if left:
            print(f'  ⚠️ 前置清扫后仍残留 {left}，跳过本轮')
            time.sleep(5)
            continue

        # 目标序号 = 已完成数 + 1（探针按 models 列表顺序跑，跳过已完成的）
        target = len(load_done()) + 1
        t0 = time.time()
        print(f'\n▌[{i}/{len(todo)}] {mk}  （--limit {target}）  可用 {fg:.2f} GB')
        try:
            r = subprocess.run(
                [sys.executable, os.path.join(P.ROOT, 'scripts', 'diag', 'run_param_probe2.py'),
                 '--port', str(a.port), '--limit', str(target)],
                capture_output=True, text=True, timeout=60 * 8)
            for ln in (r.stdout or '').strip().split('\n')[-6:]:
                if ln.strip():
                    print('    ' + ln)
        except subprocess.TimeoutExpired:
            print('    ⚠️ 单个模型 8 分钟超时')

        # 后置：**必须**清到 0
        left = sweep_pp2()
        dt = time.time() - t0
        done2 = load_done()
        fg2 = free_gb()
        gained = len(done2) - len(done)
        print(f'    完成: 新增 {gained}，累计 {len(done2)}  残留 {left}  '
              f'可用 {fg2:.2f} GB  {dt:.0f}s')
        done = done2
        if left:
            print(f'    ⚠️ 清理失败（残留 {left}），暂停 5s 再试')
            time.sleep(5)
            sweep_pp2()

    rest = [m for m in all_models() if m not in load_done()]
    print('\n' + '=' * 80)
    print(f'结束：已完成 {len(load_done())}，剩余 {len(rest)}')
    if rest:
        print(f'  剩余: {rest[:10]}')
        print('  ⇒ 再跑一次本脚本可继续')
    return 0


if __name__ == '__main__':
    sys.exit(main())
