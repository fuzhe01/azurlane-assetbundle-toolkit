#!/usr/bin/env python3
"""S514 探针资源闸门：全局单实例 + 起 Chrome 前清理残留。

## 用法（在每个探针 main() 的最开头调用一次）
```python
import probe_guard
if not probe_guard.acquire('my_probe_name'):
    print('[SKIP] 已有探针在跑（多 Chrome 并发会打满内存/CPU）')
    return 2
try:
    ...探针主体...
finally:
    probe_guard.release()
```

## 为什么必须单实例（实测根因）
```
每个 Chrome headless + swiftshader ≈ 160~300 MB，WebGL 软渲染时 CPU 单核 100%
⇒ 两个探针并行 = 2 × Chrome 同时软渲染 ⇒ 设备卡顿
⇒ 而且 kill 后进程树 18 个进程需要 1~2 秒才完全退出
   ⇒ 紧接着起下一个会**叠加**
```
"""
import atexit
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOCK = os.path.join(ROOT, '.diag', 'probe.lock')
MAX_RESIDUAL = 0          # 允许的残留 Chrome 进程数（0 = 必须先清空）

_OWNER = None


def _read_lock():
    try:
        with open(LOCK, 'r', encoding='utf-8') as f:
            parts = f.read().strip().split('|')
            if len(parts) >= 2:
                return parts[0], int(parts[1]), float(parts[2]) if len(parts) > 2 else 0
    except Exception:
        pass
    return None, None, None


def _alive(pid):
    """Windows 上不要用 os.kill(pid,0)（它是真杀）。用 OpenProcess+GetExitCodeProcess。"""
    try:
        import ctypes
        PROCESS_QUERY_LIMITED = 0x1000
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED, False, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return bool(ok) and code.value == 259   # STILL_ACTIVE
    except Exception:
        return False


def residual_chrome():
    """当前 .diag profile 的 Chrome 进程数。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\""
              " | Where-Object { $_.CommandLine -match '\\.diag' }).Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=25,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1


def purge_residual(timeout=12.0):
    """清掉 .diag profile 的残留 Chrome，等到归零。

    ## ═══ 🔴 S766 `AL_NO_PURGE=1` 逃生开关（清理只留一个权威来源）═══
    ```
    真凶（S766 确认，审核逐行读源码定位）：
      L176-179 是**无条件**路径：
        if time.time() - t0 > timeout:
            purge_residual()        ← 不看是谁在跑，直接按 `[.]diag` 全杀
      而本函数的匹配 `CommandLine -match '[.]diag'`
        ⇒ **命中所有 .diag profile 的 Chrome**，包括**正在跑的那一步**

    触发链条：
      wf16 第 4 步 → interact_verify → ensure_single → wait_chrome_free
      → 前序 3 步残留累积 ⇒ .diag Chrome > 24
      → 等 25 秒不降 ⇒ **超时无条件 purge**
      → 把正在跑的 Chrome 也杀掉 ⇒ Stop-Process = TerminateProcess
      ⇒ **退出码 -1** ✅
    ```
    ## 为什么"单独跑 rc=0"
    ```
    单独跑时 .dia Chrome < 24 ⇒ 不进 purge 分支 ⇒ 正常
    串联时前序残留累积 ⇒ 触发 ⇒ 杀掉自己
    ```
    ## 判据
    ```
    清理动作只能有**一个权威来源**：
      · 单独跑探针：probe_guard 的 purge 是唯一清理者 ⇒ 保持生效
      · wf16 串跑：wf16 自己每步前有 `_reap_stale_chrome()` ⇒ **必须关掉 purge**
        （两层叠加 = 互杀）
    ```
    """
    if os.environ.get('AL_NO_PURGE') == '1':
        # 逃生：不动任何进程（由调用方自己的清理层负责）
        return True
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\""
            " | Where-Object { $_.CommandLine -match '\\.diag' }"
            " | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if residual_chrome() == 0:
            return True
        time.sleep(0.5)
    return residual_chrome() == 0


def acquire(name, wait_s=0.0):
    """占用全局探针锁。返回 True=拿到，False=已有别人在跑。"""
    global _OWNER
    t0 = time.time()
    while True:
        owner, pid, ts = _read_lock()
        if owner is None or pid is None:
            break                        # 无锁
        if _alive(pid):
            if time.time() - t0 >= wait_s:
                print('[GUARD] 已有探针在跑: %s (pid=%s)' % (owner, pid))
                return False
            time.sleep(1.0)
            continue
        # 锁主已死 ⇒ 陈旧锁，可清理
        try:
            os.remove(LOCK)
        except OSError:
            pass
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    with open(LOCK, 'w', encoding='utf-8') as f:
        f.write('%s|%d|%.3f' % (name, os.getpid(), time.time()))
    _OWNER = name
    atexit.register(release)
    # 起 Chrome 前清残留（这是内存/CPU 叠加的直接原因）
    n = residual_chrome()
    if n > MAX_RESIDUAL:
        print('[GUARD] 检测到 %d 个残留 Chrome ⇒ 强制清理并等待归零' % n)
        if not purge_residual():
            print('[GUARD] ⚠️ 残留未清空，可能仍有叠加风险')
    return True


def release():
    global _OWNER
    if _OWNER is None:
        return
    try:
        owner, pid, _ = _read_lock()
        if owner == _OWNER and pid == os.getpid():
            os.remove(LOCK)
    except OSError:
        pass
    _OWNER = None

# ═══ S515 进程级硬上限：不依赖锁文件，直接看 Chrome 进程数 ═══
MAX_CHROME_PROCS = 24      # 单个 headless 实例约 12~20 个进程；24 留余量


def chrome_procs():
    """当前 .diag profile 的 Chrome 进程数（-1 = 查询失败）。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\""
              " | Where-Object { $_.CommandLine -match '\\.diag' }).Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=30,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1


def wait_chrome_free(max_procs=None, timeout=25.0, tag=''):
    """起 Chrome 前的硬上限：等到进程数 <= max_procs 才返回。

    ## 为什么必须这一层（S515 实测）
    ```
    锁文件只能挡住"遵守锁的脚本"，挡不住没加闸门的脚本
    ⇒ 实测 32 个 .diag Chrome 进程 + 2 个并发探针 ⇒ CPU 打满
    ⇒ 所以必须有**进程级**兜底：不看你有没有拿锁，只看现在有几个 Chrome
    ```
    """
    cap = MAX_CHROME_PROCS if max_procs is None else max_procs
    t0 = time.time()
    while True:
        n = chrome_procs()
        if n < 0:
            return True                      # 查询失败不阻塞（避免死等）
        if n <= cap:
            return True
        if time.time() - t0 > timeout:
            print('[GUARD%s] ⚠️ Chrome 进程 %d 个仍 > %d，强制清理' % (tag, n, cap))
            purge_residual()
            return chrome_procs() <= cap
        if time.time() - t0 > 2.0 and int(time.time() - t0) % 4 < 1:
            print('[GUARD%s] 等待 Chrome 归零：当前 %d 个（上限 %d）' % (tag, n, cap))
        time.sleep(1.0)


def ensure_single(tag='', timeout=25.0):
    """起 Chrome 前的统一入口：先拿锁语义（已是单实例时无副作用），再等进程归零。"""
    return wait_chrome_free(timeout=timeout, tag=tag)
