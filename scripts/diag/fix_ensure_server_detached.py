#!/usr/bin/env python3
"""S757 修 `_ensure_server`：必须用 **DETACHED** 启动服务器（不能是探针子进程）。

## 🔴 决定性证据链（三轮实测）
```
S750 我用「本进程内 Popen」拉起服务器（为"同生命周期"）
  ⇒ WF-16 中途服务器死，日志为空（非异常退出）
S755 加 while True 重启 + 完整日志 ⇒ 仍死，日志**仍为空**
S756 加心跳 ⇒ 独立 DETACHED 启动的服务器**活了 65 次心跳（~325s）**，
      跑完前 8 步仍监听、rc=0 ✅

⇒ **结论：服务器不能是任何探针的子进程**
   因为 `chrome_tree.kill_tree()` 用 `taskkill /T /F /PID <pid>`（**杀整棵进程树**）
   ⇒ 探针退出时把它自己拉起的服务器**连带杀掉**
   ⇒ 后续步骤全部 chrome-error ⇒ 这就是"第 4 步间歇"的真根因
```

## 修法
```
`_ensure_server` 改为：
  ① 先探测（可达 ⇒ 直接返回，不启动任何东西）
  ② 不可达 ⇒ 用 **DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP** 启动
     ⇒ 脱离父进程树 ⇒ 不会被 `kill_tree` 连带杀
  ③ **不注册 atexit**（服务器要跨探针存活；它自己有 while True 守护）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S757' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    here = os.path.dirname(os.path.abspath(__file__))
    proc = subprocess.Popen(
        [sys.executable, os.path.join(here, 'serve_robust.py'), str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        _t.sleep(0.4)
        if _alive():
            print('[S750] 已在 8778 拉起健壮服务器（本进程子进程 PID=%d）'
                  % proc.pid, flush=True)
            import atexit
            atexit.register(lambda: (proc.terminate()
                                     if proc.poll() is None else None))
            return proc, True
    return proc, False"""

    NEW = """    here = os.path.dirname(os.path.abspath(__file__))
    # ═══ 🔴 S757 必须用 **DETACHED** 启动（不能是探针子进程）═══
    # ## 决定性证据链（三轮实测）
    # ```
    # S750 本进程内 Popen（为"同生命周期"）⇒ WF-16 中途服务器死，日志空（非异常）
    # S755 加 while True 重启 + 完整日志 ⇒ 仍死，日志**仍为空**
    # S756 加心跳 ⇒ **独立 DETACHED** 启动的服务器活了 **65 次心跳（~325s）**，
    #      跑完前 8 步仍监听、rc=0 ✅
    # ```
    # ## 根因
    # ```
    # `chrome_tree.kill_tree()` 用 `taskkill /T /F /PID <pid>`（**杀整棵进程树**）
    # ⇒ 探针退出时把它**自己拉起的**服务器连带杀掉
    # ⇒ 后续步骤全部 chrome-error ⇒ 这才是"第 4 步间歇"的真根因
    # ```
    # ## 修法：DETACHED 脱离 + **不注册 atexit**（服务器要跨探针存活）
    _DETACHED = 0x00000008 | 0x00000200    # DETACHED_PROCESS | NEW_PROCESS_GROUP
    proc = subprocess.Popen(
        [sys.executable, os.path.join(here, 'serve_robust.py'), str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=_DETACHED, close_fds=True)
    for _ in range(40):
        _t.sleep(0.4)
        if _alive():
            print('[S757] 已在 %d 拉起**脱离式**健壮服务器（PID=%d，'
                  '不会被 kill_tree 连带杀）' % (port, proc.pid), flush=True)
            return proc, True
    return proc, False"""

    if OLD not in t:
        print('FAIL: _ensure_server 的 Popen 锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 同时：_reap_stale_chrome 不应影响 python（已确认只杀 chrome/msedge）
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())