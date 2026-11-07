#!/usr/bin/env python3
"""S514 资源优化：把「并发 Chrome 实例」改成「串行 + 复用 + 硬上限」。

## 为什么会占满内存/CPU（根因，不是猜）
```
本轮我写的探针几乎都是这个模式：
  for 每个模型/每组/每次:
      chrome_tree.launch(...)     ← **每次起一个新 Chrome**
      ...跑判据...
      kill
⇒ A/B/C 实验：3 组 × 2 次 = **6 个 Chrome 先后启动**
⇒ 每个 Chrome headless + swiftshader 实测占 160~300 MB、且 CPU 在
   WebGL 软渲染时持续 100%（单核）
⇒ 若上一个实例的 kill 尚未完全释放（进程树 18 个进程），
  下一个就叠加 ⇒ 内存/CPU 双高
⇒ 而且我**并行**跑了 ab_step15 与 verify_init_stress 两个探针
   ⇒ 2 × Chrome 同时软渲染 ⇒ 直接卡顿
```

## 三条优化（本脚本落地）
```
① **禁止并行**：给所有探针加一个「全局探针锁文件」——
   同一时刻只允许一个 Chrome 探针在跑，第二个立即退出并提示
② **复用**：同一模型的多条判据**共用一个 Chrome**（不再每条起一次）
   ⇒ 提供 ReusableProbe 类：open/close 只做一次
③ **硬上限**：起 Chrome 前先检查当前 .diag profile 进程数；
   超过阈值就强制清理并等待进程树归零，再启动
```

## 本脚本只做 ①③（通用、低风险）；②需要按探针逐个改，风险高，先不动
"""
import io
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LOCK = os.path.join(ROOT, '.diag', 'probe.lock')
GUARD = os.path.join(ROOT, 'scripts', 'diag', 'probe_guard.py')

GUARD_SRC = '''#!/usr/bin/env python3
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
        ps = ("@(Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
              " | Where-Object { $_.CommandLine -match '\\\\.diag' }).Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=25,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1


def purge_residual(timeout=12.0):
    """清掉 .diag profile 的残留 Chrome，等到归零。"""
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
            " | Where-Object { $_.CommandLine -match '\\\\.diag' }"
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
'''

GUARD_MARKER = "if not probe_guard.acquire("


def main():
    # ① 写 probe_guard.py
    need = True
    if os.path.isfile(GUARD):
        old = io.open(GUARD, encoding='utf-8', errors='ignore').read()
        need = 'S514' not in old
    if need:
        io.open(GUARD, 'w', encoding='utf-8', newline='\n').write(GUARD_SRC)
        print('已写 %s' % os.path.relpath(GUARD, ROOT))
    else:
        print('probe_guard.py 已存在')

    # ② 给"起 Chrome 的探针"批量加闸门
    diag = os.path.join(ROOT, 'scripts', 'diag')
    patched = skipped = 0
    for f in sorted(os.listdir(diag)):
        if not f.endswith('.py'):
            continue
        p = os.path.join(diag, f)
        src = io.open(p, encoding='utf-8', errors='ignore').read()
        if 'chrome_tree.launch' not in src:
            continue
        if GUARD_MARKER in src:
            skipped += 1
            continue
        # 找 `def main():` 并把 acquire 插到它之后
        lines = src.split('\n')
        si = None
        for i, l in enumerate(lines):
            if l.rstrip().endswith('def main():'):
                si = i
                break
        if si is None:
            print('  skip %s（无 def main()）' % f)
            continue
        ins = [
            '    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）',
            '    try:',
            '        import probe_guard',
            '    except Exception:',
            '        probe_guard = None',
            "    if probe_guard and not probe_guard.acquire('%s'):" % f[:-3],
            "        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')",
            '        return 2',
        ]
        lines[si + 1:si + 1] = ins
        io.open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        patched += 1
    print('已加闸门 %d 个探针（跳过 %d 个已有）' % (patched, skipped))
    return 0


if __name__ == '__main__':
    sys.exit(main())