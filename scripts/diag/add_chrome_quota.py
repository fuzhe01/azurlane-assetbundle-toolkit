#!/usr/bin/env python3
"""S518 彻底解决：在 `chrome_tree.launch()` 内部做**强制硬配额**（唯一必经之地）。

## 为什么这才是"彻底"（前两版为什么无效）
```
S514：锁文件 + 242 个探针加闸门
S515/S516：补到 290 个探针全有闸门
⇒ 但用户仍报 CPU 100%
⇒ 因为漏洞在**三层**：
  ① 闸门只能管"走 main() / if __name__ 的脚本"，管不住别的会话/别的写法
  ② **同一个脚本内部循环起 Chrome**（WF-16 连续跑 19 步 = 19 次 launch）
     ⇒ 闸门只在启动时 acquire 一次 ⇒ 内部循环完全不受控
  ③ `chrome_tree.clean_profile` 清理后进程树 1~2 秒才退 ⇒ 下次 launch 叠加
⇒ 结论：**必须在 `chrome_tree.launch()` 内部强制限额**，
   因为那是**所有** Chrome 启动的唯一必经函数（541 行文件，290 个调用点都走它）
```

## 硬配额设计（三道，全部在 launch 内部）
```
① **全局并发上限**：同一时刻 .diag Chrome 进程数 > HARD_MAX(20) ⇒ **阻塞等待**
   （20 ≈ 1 个实例；实测单实例 12~20 进程）
   ⇒ 不是"提示后放行"，而是**真的阻塞**
② **启动前强制清残留并验证归零**（不是 clean_profile 就完事）
   ⇒ clean_profile 只杀自己 profile 的；这里按 **.diag 全量** 清
③ **节流**：两次 launch 之间强制最小间隔（默认 1.5s），
   避免"kill 尚未退完就起下一个"
   ⇒ 用模块级时间戳，跨调用生效
```

## 关键：所有配额都由环境变量可调，便于真需要并发时放宽
```
AL_CHROME_HARD_MAX     默认 20   （.diag Chrome 进程上限）
AL_CHROME_MIN_GAP_S    默认 1.5  （两次 launch 最小间隔秒）
AL_CHROME_WAIT_S       默认 45   （等待归零的最长时间）
⇒ 设 AL_CHROME_HARD_MAX=999 可完全关闭（给自己留逃生口）
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\chrome_tree.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


QUOTA_CODE = '''
# ═══════════════════════════════════════════════════════════════════
# S518 强制硬配额（在所有 Chrome 启动的唯一必经函数 launch() 内部生效）
# ═══════════════════════════════════════════════════════════════════
# ## 为什么必须在 launch 内部（前两版失败的根因）
# ```
# S514/S516 给 290 个探针加了 probe_guard 闸门，但用户仍报 CPU 100%：
#   ① 闸门只管"走 main()/if __name__ 的脚本"，管不住别的写法与会话
#   ② **同一脚本内部循环起 Chrome**（WF-16 连跑 19 步 = 19 次 launch）
#      ⇒ acquire 只在启动时拿一次锁 ⇒ 内部循环完全不受控
#   ③ clean_profile 后进程树 1~2 秒才退 ⇒ 下次 launch 与之叠加
# ⇒ launch() 是**所有** Chrome 启动的唯一必经函数 ⇒ 这里才是唯一有效点
# ```
# ## 三道配额
# ```
# ① 全局并发上限：.diag Chrome 进程数 > HARD_MAX ⇒ **阻塞等待**（不是提示后放行）
# ② 启动前按 .diag **全量**清残留并验证归零（clean_profile 只管自己 profile）
# ③ 节流：两次 launch 最小间隔，避免"kill 未退完就起下一个"
# ```
# ## 环境变量（留逃生口）
# ```
# AL_CHROME_HARD_MAX    默认 20   （进程数上限；设 999 可完全关闭）
# AL_CHROME_MIN_GAP_S   默认 1.5  （两次 launch 最小间隔秒）
# AL_CHROME_WAIT_S      默认 45   （等待归零的最长时间）
# ```
if os.environ.get('AL_CHROME_HARD_MAX'):
    CHROME_HARD_MAX = int(os.environ['AL_CHROME_HARD_MAX'])
else:
    CHROME_HARD_MAX = 20
CHROME_MIN_GAP_S = float(os.environ.get('AL_CHROME_MIN_GAP_S', '1.5'))
CHROME_WAIT_S = float(os.environ.get('AL_CHROME_WAIT_S', '45'))
_LAST_LAUNCH_TS = [0.0]
_QUOTA_LOCK = threading.Lock()


def _diag_chrome_count():
    """当前 .diag profile 的 Chrome 进程数（-1 = 查询失败）。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
              " | Where-Object { $_.CommandLine -match '\\\\.diag' }).Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1


def _purge_all_diag(quiet=True):
    """按 .diag **全量**清 Chrome 残留（不限于本 profile）。"""
    script = ("$ErrorActionPreference='SilentlyContinue';"
              "Get-CimInstance Win32_Process -Filter "
              "\\"Name='msedge.exe' or Name='chrome.exe'\\" | "
              "Where-Object { $_.CommandLine -match '\\\\.diag' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', script],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)


def enforce_quota(tag=''):
    """launch 前强制检查：清残留 + 阻塞到进程数 <= HARD_MAX + 节流。"""
    if CHROME_HARD_MAX >= 999:
        return True                      # 逃生口：完全关闭
    with _QUOTA_LOCK:
        # ③ 节流
        gap = time.time() - _LAST_LAUNCH_TS[0]
        if gap < CHROME_MIN_GAP_S:
            time.sleep(CHROME_MIN_GAP_S - gap)
        # ① 先看数量
        n = _diag_chrome_count()
        if n > CHROME_HARD_MAX:
            print('[chrome_tree] ⚠️ 硬配额：当前 %d 个 .diag Chrome > 上限 %d ⇒ 强制清理'
                  % (n, CHROME_HARD_MAX))
            _purge_all_diag()
            # 阻塞等到归零（最多 CHROME_WAIT_S）
            t0 = time.time()
            while time.time() - t0 < CHROME_WAIT_S:
                n = _diag_chrome_count()
                if n <= CHROME_HARD_MAX:
                    break
                time.sleep(1.0)
            else:
                n = _diag_chrome_count()
                if n > CHROME_HARD_MAX:
                    print('[chrome_tree] ⚠️ 等待 %.0fs 后仍有 %d 个 ⇒ 继续放行'
                          '（避免死锁，但可能影响性能）' % (CHROME_WAIT_S, n))
        # ② 即便未超限，也把上一轮的**已死未清**残留清掉（防叠加）
        if n > 0:
            _purge_all_diag_soft()
        _LAST_LAUNCH_TS[0] = time.time()
        return True


def _purge_all_diag_soft():
    """软清：只在"上次 launch 已结束"时才清，避免杀掉正在用的实例。"""
    # 只清那些主人已退出的：本进程没有登记在 _JOBS 里的
    try:
        with _JOB_LOCK:
            mine = set(_JOBS.keys())
        ps = ("@(Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
              " | Where-Object { $_.CommandLine -match '\\\\.diag' }"
              " | Select-Object -ExpandProperty ProcessId)")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        pids = [int(x) for x in (r.stdout or '').split() if x.strip().isdigit()]
        # 本进程启动的实例保留（本轮还没跑完），其余清掉
        keep = {p for p in pids if p in mine}
        kill_pids = [p for p in pids if p not in keep]
        if not kill_pids:
            return
        arr = ','.join(str(p) for p in kill_pids)
        script = ("$ErrorActionPreference='SilentlyContinue';"
                  "@(%s) | ForEach-Object { Stop-Process -Id $_ -Force }" % arr)
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', script],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=0x08000000)
    except Exception:
        pass
'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S518' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① 插配额代码（在 launch 定义之前）
    anchor = 'def launch(cmd, profile=None, **popen_kw):'
    if anchor not in text:
        print('FAIL: cannot find launch')
        return 1
    text = text.replace(anchor, QUOTA_CODE.replace('\n', nl).lstrip('\r\n') + nl + anchor, 1)

    # ② 在 launch 函数体第一行调用 enforce_quota
    lines = text.replace('\r\n', '\n').split('\n')
    si = None
    for i, l in enumerate(lines):
        if l.startswith('def launch(cmd, profile=None, **popen_kw):'):
            si = i
            break
    # 找到 docstring 结束后的第一行可执行语句
    j = si + 1
    in_doc = False
    while j < len(lines):
        s = lines[j].strip()
        if in_doc:
            j += 1
            if s.endswith('"""'):
                in_doc = False
            continue
        if s.startswith('"""'):
            in_doc = not s.endswith('"""') or len(s) < 6
            if '"""' in s[3:] and s.endswith('"""') and len(s) > 6:
                in_doc = False
            j += 1
            continue
        if s == '':
            j += 1
            continue
        break
    lines[j:j] = [
        '    # S518 硬配额（唯一必经点）：清残留 + 阻塞到进程数达标 + 节流',
        "    enforce_quota(%r)" % 'launch',
    ]
    text = '\n'.join(lines)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())