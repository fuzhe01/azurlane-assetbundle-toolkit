#!/usr/bin/env python3
"""S758 手动启动一次长期存活的健壮服务器（**孤儿进程**，不被任何 Job 持有）。

## 为什么必须手动启动（根因）
```
`chrome_tree` 用 Job Object 兜底（`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` +
`AssignProcessToJobObject`）⇒ 探针一退出，内核把 job 内**所有**进程杀光
⇒ 任何"由探针启动的"服务器都会被连带杀死（DETACHED 也不阻止，它只脱离进程树）
⇒ 而外层 python 立即退出、服务器成**孤儿**的方式 ⇒ 实测活了 325 秒 ✅
```

## 用法（跑一次即可，服务器长期存活）
```
py -3 scripts/diag/start_server_once.py            # 默认 8778
py -3 scripts/diag/start_server_once.py 8777       # 指定端口
```
"""
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
DETACHED = 0x00000008 | 0x00000200


def alive(port):
    try:
        with urllib.request.urlopen(
                'http://127.0.0.1:%d/gallery_v2/index.html' % port,
                timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8778
    if alive(port):
        print('服务器已在 %d 上存活（无需重启）' % port)
        return 0
    here = os.path.dirname(os.path.abspath(__file__))
    # 关键：**外层 python 立即退出** ⇒ 服务器成孤儿 ⇒ 不被 Job 持有
    subprocess.Popen([sys.executable, os.path.join(here, 'serve_robust.py'),
                      str(port)],
                     cwd=ROOT, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     creationflags=DETACHED, close_fds=True)
    for _ in range(30):
        time.sleep(0.4)
        if alive(port):
            print('✅ 服务器已启动（孤儿进程，端口 %d）' % port)
            print('   用法：py -3 scripts/diag/start_server_once.py %d' % port)
            return 0
    print('❌ 启动失败（端口 %d）；看 .diag/serve_robust.log' % port)
    return 1


if __name__ == '__main__':
    sys.exit(main())
