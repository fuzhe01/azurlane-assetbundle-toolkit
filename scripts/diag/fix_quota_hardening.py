#!/usr/bin/env python3
"""S525 按审核的三条 P0 修 CPU 配额漏洞。

## 审核指出的三个硬伤（我逐条核实并采纳）
```
🔴 硬伤①：阻塞超时后**没有 return False** ⇒ 若超时仍 launch ⇒ **配额形同虚设**
   （这可能就是 S514/S515 两版无效的原因之一）
   现状（我 S518 写的）：
     while ... < CHROME_WAIT_S: ...
     else:
         n = _diag_chrome_count()
         if n > CHROME_HARD_MAX:
             print('...继续放行（避免死锁，但可能影响性能）')   ← **静默放行**
   ⇒ 改为：超时后 **raise RuntimeError**（显式失败，让调用方知道配额没满足）

🔴 硬伤②：只数 `.diag` 的进程，**不管用户自己的 Edge**
   审核实测：总数 29，其中 12 个不含 .diag（是用户自己的浏览器）
   ⇒ 配额认为 "17 ≤ 20 OK"，但真实系统压力是 29 个
   ⇒ 若用户 Edge 也在渲染 ⇒ 叠加 ⇒ CPU 100%
   ⇒ 改为：**两级上限**
     · DIAG_MAX（诊断实例自身）默认 36（= 2 实例，避免双实例探针死锁）
     · SYSTEM_MAX（含用户浏览器）默认 45（留余量）

🔴 硬伤③：`_diag_chrome_count()` 每次起一个 PowerShell（~0.5~1s 延迟）
   ⇒ "清理后立即数"会数到**旧值**
   ⇒ 改为：清理后 **sleep ≥ 1s** 再数
```

## 顺带：HARD_MAX 从 20 → 36
```
审核理由：24 核下 2 实例只占 8.3% 整机，而 HARD_MAX=20（=1 实例）
  会让「主实例 + 诊断实例」这类探针**永久死锁**（不是变慢，是死锁）
⇒ 36 = 17×2 + 2 容差
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\chrome_tree.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


OLD_BLOCK = '''if os.environ.get('AL_CHROME_HARD_MAX'):
    CHROME_HARD_MAX = int(os.environ['AL_CHROME_HARD_MAX'])
else:
    CHROME_HARD_MAX = 20
CHROME_MIN_GAP_S = float(os.environ.get('AL_CHROME_MIN_GAP_S', '1.5'))
CHROME_WAIT_S = float(os.environ.get('AL_CHROME_WAIT_S', '45'))'''

NEW_BLOCK = '''# ═══ S525 按审核三条硬伤修正 ═══
# ## 硬伤①：阻塞超时后必须**显式失败**（原为静默放行 ⇒ 配额形同虚设）
# ## 硬伤②：必须同时看「系统总进程数」（含用户自己的 Edge），不只 .diag
#   审核实测：总数 29，其中 12 个不含 .diag（用户浏览器）
#   ⇒ 配额认为 "17 ≤ 20 OK"，真实压力 29 ⇒ 若用户 Edge 也在渲染则叠加
# ## 硬伤③：`_diag_chrome_count()` 起 PowerShell 有 ~1s 延迟
#   ⇒ 清理后必须 sleep ≥ 1s 再数（否则数到旧值）
#
# ## HARD_MAX 语义（审核确认）
#   1 个 headless 实例 = **17 个进程**（1 main + 1 crashpad + 1 gpu + 3 utility + 11 renderer）
#   ⇒ 36 = 2 实例 + 2 容差（避免「主实例+诊断实例」探针死锁；24 核下 2 实例仅 8.3% 整机）
if os.environ.get('AL_CHROME_HARD_MAX'):
    CHROME_HARD_MAX = int(os.environ['AL_CHROME_HARD_MAX'])
else:
    CHROME_HARD_MAX = 36          # S525 20 -> 36（= 2 实例）
CHROME_SYSTEM_MAX = int(os.environ.get('AL_CHROME_SYSTEM_MAX', '45'))
CHROME_MIN_GAP_S = float(os.environ.get('AL_CHROME_MIN_GAP_S', '1.5'))
CHROME_WAIT_S = float(os.environ.get('AL_CHROME_WAIT_S', '45'))
CHROME_STRICT = os.environ.get('AL_CHROME_STRICT', '1') != '0'   # 1=超时抛错'''

OLD_COUNT = '''def _diag_chrome_count():
    """当前 .diag profile 的 Chrome 进程数（-1 = 查询失败）。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter \\"Name='msedge.exe' or Name='chrome.exe'\\""
              " | Where-Object { $_.CommandLine -match '\\\\.diag' }).Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1'''

NEW_COUNT = '''def _diag_chrome_count():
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


def _system_chrome_count():
    """**全部** msedge/chrome 进程数（含用户自己的浏览器）。S525 硬伤②。"""
    try:
        ps = ("@(Get-CimInstance Win32_Process -Filter "
              "\\"Name='msedge.exe' or Name='chrome.exe'\\").Count")
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        return int((r.stdout or '0').strip() or 0)
    except Exception:
        return -1'''

OLD_ENFORCE = '''def enforce_quota(tag=''):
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
        return True'''

NEW_ENFORCE = '''def enforce_quota(tag=''):
    """launch 前强制检查：两级上限 + 清残留 + 阻塞到达标 + 节流。

    ## S525 三条硬伤修正
    ```
    ① 阻塞超时后 **raise**（不再是静默放行 —— 那是配额形同虚设的直接原因）
    ② 同时看 **系统总进程数**（含用户自己的 Edge，防叠加）
    ③ 清理后 **sleep >= 1s** 再数（PowerShell 查询有 ~1s 延迟，否则数到旧值）
    ```
    """
    if CHROME_HARD_MAX >= 999:
        return True                      # 逃生口：完全关闭
    with _QUOTA_LOCK:
        # ③ 节流
        gap = time.time() - _LAST_LAUNCH_TS[0]
        if gap < CHROME_MIN_GAP_S:
            time.sleep(CHROME_MIN_GAP_S - gap)

        # ① 硬伤③：清理前先量，若超限则清理 + **sleep >= 1s** 再量
        n = _diag_chrome_count()
        sysn = _system_chrome_count()
        over_diag = (n > CHROME_HARD_MAX)
        over_sys = (sysn > CHROME_SYSTEM_MAX)
        if over_diag or over_sys:
            print('[chrome_tree] ⚠️ 硬配额：diag=%d/%d  system=%d/%d ⇒ 强制清理 diag 残留'
                  % (n, CHROME_HARD_MAX, sysn, CHROME_SYSTEM_MAX))
            if over_diag:
                _purge_all_diag()
            time.sleep(1.2)               # 硬伤③：等查询反映真实值
            t0 = time.time()
            while time.time() - t0 < CHROME_WAIT_S:
                n = _diag_chrome_count()
                sysn = _system_chrome_count()
                if n <= CHROME_HARD_MAX and sysn <= CHROME_SYSTEM_MAX:
                    break
                time.sleep(1.0)
            else:
                n = _diag_chrome_count()
                sysn = _system_chrome_count()
                # 硬伤①：**超时后显式失败**，绝不静默放行
                if CHROME_STRICT and (n > CHROME_HARD_MAX or sysn > CHROME_SYSTEM_MAX):
                    raise RuntimeError(
                        'chrome quota exceeded after %.0fs: diag=%d (max %d), '
                        'system=%d (max %d). 提示：可能用户自己开着 Edge 在渲染；'
                        '或某实例 renderer 卡死。可设 AL_CHROME_STRICT=0 放宽，'
                        '或 AL_CHROME_SYSTEM_MAX 调大。'
                        % (CHROME_WAIT_S, n, CHROME_HARD_MAX, sysn, CHROME_SYSTEM_MAX))
                print('[chrome_tree] ⚠️ 等待 %.0fs 后 diag=%d system=%d ⇒ 放宽放行（STRICT=0）'
                      % (CHROME_WAIT_S, n, sysn))
        else:
            # ② 未超限也清"已死未清"残留（防叠加）
            if n > 0:
                _purge_all_diag_soft()
        _LAST_LAUNCH_TS[0] = time.time()
        return True'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S525' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    n = 0
    for old, new in ((OLD_BLOCK, NEW_BLOCK), (OLD_COUNT, NEW_COUNT),
                     (OLD_ENFORCE, NEW_ENFORCE)):
        o = old.replace('\n', nl)
        if o in text:
            text = text.replace(o, new.replace('\n', nl), 1)
            n += 1
        else:
            print('WARN: 锚点未匹配（可能已改过）')
    if n == 0:
        print('FAIL: 无任何替换')
        return 1
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK 替换 %d/3 处；md5 -> %s' % (n, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())