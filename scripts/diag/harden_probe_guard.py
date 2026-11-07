#!/usr/bin/env python3
"""S515 加固闸门：本轮实测 CPU 仍 100%，根因是**闸门有两侧漏洞**。

## 实测证据（用户第二次反馈"cpu 还是 100%"）
```
Chrome(.diag): **32 个进程**   python: **3 个**
其中：8832 = ab_step15.py（我的）
      19708 = diag_clip_finished.py（**不是我起的**）
⇒ 32 个 Chrome ≈ 4~6 个 headless 实例在同时软渲染
⇒ 内存 13.3/15.7 GB，CPU 打满
```

## 两个漏洞
```
漏洞①：`acquire()` 只挡住「同一把锁」的并发，挡不住**没加闸门的脚本**
  ⇒ diag_clip_finished.py 没有 acquire（它是那个"skip 无 def main()"的漏网之鱼）
  ⇒ 闸门对这种脚本完全无效

漏洞②：`ab_step15.py` **内部**循环起 Chrome（3组×2次=6 个实例），
  虽然串行，但 `chrome_tree.kill` 后进程树要 1~2 秒才退
  ⇒ 下一次 launch 与之叠加 ⇒ 同一时刻可能有 2~3 个实例共存
```

## 修法（三条，全部要落地）
```
① **兜底闸门（进程级）**：起 Chrome 前**无条件**检查全局 Chrome 计数，
   超过 MAX（默认 1 个实例 ≈ 20 个进程）就**阻塞等待**，而不是只依赖锁文件
   ⇒ 这样即使别的脚本没加闸门也能被拦住
② **给漏网脚本补闸门**：把 `if __name__ == '__main__':` 之前的顶层代码
   也算进来（现在只补 `def main()` 的）
③ **ab_step15 内部改**：每次 launch 后 sleep 到进程数归零再继续；
   或者干脆一次 launch 跑完所有组（复用同一 Chrome）
```

## 本脚本只做 ①②（通用）；③ 针对 ab_step15 单独改
"""
import io
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
GUARD = os.path.join(ROOT, 'scripts', 'diag', 'probe_guard.py')

# ── 加固后的 probe_guard：新增 wait_chrome_free() 硬上限 ──
EXTRA = '''
# ═══ S515 进程级硬上限：不依赖锁文件，直接看 Chrome 进程数 ═══
MAX_CHROME_PROCS = 24      # 单个 headless 实例约 12~20 个进程；24 留余量


def chrome_procs():
    """当前 .diag profile 的 Chrome 进程数（-1 = 查询失败）。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
              " | Where-Object { $_.CommandLine -match '\\\\.diag' }).Count")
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
'''


def main():
    text = io.open(GUARD, encoding='utf-8', errors='ignore').read()
    if 'S515' not in text:
        text = text.rstrip('\n') + '\n' + EXTRA
        io.open(GUARD, 'w', encoding='utf-8', newline='\n').write(text)
        print('已给 probe_guard 加 wait_chrome_free / ensure_single')
    else:
        print('probe_guard 已有 S515')

    # ② 给漏网脚本补闸门（含顶层代码但没有 def main() 的）
    diag = os.path.join(ROOT, 'scripts', 'diag')
    fixed = 0
    for f in sorted(os.listdir(diag)):
        if not f.endswith('.py'):
            continue
        p = os.path.join(diag, f)
        src = io.open(p, encoding='utf-8', errors='ignore').read()
        if 'chrome_tree.launch' not in src:
            continue
        if 'probe_guard' in src:
            continue
        # 找 if __name__ == '__main__'
        m = re.search(r"^if __name__ == ['\"]__main__['\"]:\s*$", src, re.M)
        if not m:
            continue
        # 在它之前插入（模块顶层执行前）
        ins = (
            "# S515 资源闸门（顶层执行的脚本也要挡：实测 32 个 Chrome 打满 CPU）\n"
            "try:\n"
            "    import probe_guard\n"
            "    if not probe_guard.ensure_single(%r):\n"
            "        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')\n"
            "        raise SystemExit(2)\n"
            "except SystemExit:\n"
            "    raise\n"
            "except Exception:\n"
            "    pass\n\n" % f[:-3]
        )
        lines = src.split('\n')
        # 找到 m.start() 对应的行
        pos = src[:m.start()].count('\n')
        lines[pos:pos] = ins.split('\n')
        io.open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        fixed += 1
        print('  补闸门: %s' % f)
    print('补 %d 个顶层脚本' % fixed)

    # ③ 校验所有起 Chrome 的脚本都有闸门
    missing = []
    for f in sorted(os.listdir(diag)):
        if not f.endswith('.py'):
            continue
        p = os.path.join(diag, f)
        src = io.open(p, encoding='utf-8', errors='ignore').read()
        if 'chrome_tree.launch' in src and 'probe_guard' not in src:
            missing.append(f)
    print('')
    if missing:
        print('⚠️ 仍无闸门 %d 个: %s' % (len(missing), missing[:8]))
    else:
        print('✅ 所有起 Chrome 的脚本都有闸门')
    return 0


if __name__ == '__main__':
    sys.exit(main())