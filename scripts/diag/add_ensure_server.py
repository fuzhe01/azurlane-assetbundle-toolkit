#!/usr/bin/env python3
"""S750 让 wf16_regression.py 自己拉起健壮服务器（同生命周期，避免被父进程带走）。

## 决定性（S749 实测）
```
我 S749 写了健壮服务器并 Start-Process 启动 ⇒ HTTP 200 ✅
但跑 WF-16 时它**又退出了**，且 stderr 为空（不是崩溃）
⇒ 说明是**被父进程生命周期带走**（PowerShell 退出 ⇒ 附着的子进程被终止）
⇒ 需在 WF-16 自己进程内拉起服务器 ⇒ 同生命周期 ⇒ 不会被带走
另外：服务器挂掉后探针等 100s 才放弃（`[antu_2] retry 1: 100s 内模型未加载`）
⇒ 这也是"慢"的原因
```

## 实现
```
给 wf16_regression.py 加 `--ensure-server`（默认开）：
  ① 探测 8778 是否可用
  ② 不可用 ⇒ 用 subprocess.Popen 起 serve_robust.py（**本进程的子进程**）
  ③ 等它就绪（轮询 HTTP）
  ④ atexit 里关掉（同生共死）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


HELPER = '''def _ensure_server(port):
    """S750 确保 8778 有服务器；没有就**在本进程内**拉起 serve_robust.py。

    ## 为什么必须本进程内（S749 实测）
    ```
    Start-Process 启动的服务器 ⇒ 跑 WF-16 时"又退出"且 stderr 空
    ⇒ 被父进程生命周期带走（PowerShell 退出 ⇒ 附着子进程被终止）
    ⇒ 改为本进程 Popen（同生命周期）⇒ 不会被带走
    ```
    返回 (proc_or_None, url_ok)
    """
    import socket as _sock
    import time as _t
    import urllib.request as _url

    def _alive():
        try:
            with _sock.create_connection(('127.0.0.1', port), timeout=2):
                pass
            _url.urlopen('http://127.0.0.1:%d/gallery_v2/index.html' % port,
                         timeout=5).read(64)
            return True
        except Exception:
            return False

    if _alive():
        return None, True

    here = os.path.dirname(os.path.abspath(__file__))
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
    return proc, False


'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S750' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 加 helper
    if 'def _reap_stale_chrome' in t:
        t = t.replace('def _reap_stale_chrome', HELPER + 'def _reap_stale_chrome', 1)
    else:
        t = t.replace('def main(', HELPER + 'def main(', 1)

    # ② 在 main 开头调用（拿 port）
    OLD = "    t0 = time.time()"
    NEW = """    # ═══ 🔴 S750 确保服务器活着（本进程内拉起，避免被父进程带走）═══
    _srv_proc, _srv_ok = _ensure_server(a.port if hasattr(a, 'port') else 8778)
    if not _srv_ok:
        print('[S750] ⚠️ 服务器未能就绪 ⇒ 后续步骤会 chrome-error', flush=True)
    t0 = time.time()"""
    if OLD in t:
        t = t.replace(OLD, NEW, 1)
        print('  ✅ 已在 main 里加 _ensure_server')
    else:
        print('  ⚠️ t0 锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())