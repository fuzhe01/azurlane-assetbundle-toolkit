#!/usr/bin/env python3
"""S758 最终处置：`_ensure_server` 改为**纯探测**（不自己启动）。

## 🔴 死因确认（S757 实测，日志 121 行 / 多个 PID）
```
服务器被**反复杀死并重建**（日志里 heartbeat #1..#23 一个 PID、#24.. 另一个 PID）
但没有 `serve_forever-err` ⇒ **不是异常退出**

根因（AGENTS.md 已写明，`chrome_tree` 的兜底）：
  `CreateJobObjectW` + `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
  + `AssignProcessToJobObject`（不要求是 job 的创建子进程）
  ⇒ 父进程一死 ⇒ 内核关闭 job 最后一个句柄 ⇒ **job 内所有进程被杀光**
⇒ **我的服务器被 assign 进探针的 job ⇒ 探针退出时被杀**
⇒ DETACHED 不阻止这个（它只脱离**进程树/控制台**，不脱离 **Job**）
⇒ `CREATE_BREAKAWAY_FROM_JOB` 在本机被拒（AGENTS.md 记录：WinError 5）

## 而"手动启动"是可行的（S756 已验证）
```
`python -c "subprocess.Popen(...DETACHED...)"` 这个**外层 python 立即退出**
⇒ 服务器成**孤儿**、没被 assign 进任何 job
⇒ 实测**活了 65 次心跳（~325s）**，跑完前 8 步 rc=0 ✅
```

## 修法
```
① `_ensure_server` 改为**纯探测**（不 Popen）：
   可达 ⇒ 返回 ok；不可达 ⇒ 返回 not-ok（由调用方报 rc=2）
② 另出 `start_server_once.py`（用户/CI 手工启动一次，长期存活）
③ wf16 在服务器不可达时：明确提示"先跑 py -3 scripts/diag/start_server_once.py"
```
"""
import hashlib
import os
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


START_SERVER = '''#!/usr/bin/env python3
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
'''


def main():
    # ① 写 start_server_once.py
    here = os.path.dirname(os.path.abspath(__file__))
    sp = os.path.join(here, 'start_server_once.py')
    io.open(sp, 'w', encoding='utf-8', newline='\n').write(START_SERVER)
    print('已写 %s' % os.path.basename(sp))

    # ② 改 _ensure_server 为纯探测
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S758' in text:
        print('wf16 已 patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    here = os.path.dirname(os.path.abspath(__file__))
    # ═══ 🔴 S757 必须用 **DETACHED** 启动（不能是探针子进程）═══"""
    idx = t.find(OLD)
    if idx < 0:
        print('FAIL: S757 块未找到')
        return 1
    # 找到该函数的 return 结尾
    end_marker = "    return proc, False"
    end_idx = t.find(end_marker, idx)
    if end_idx < 0:
        print('FAIL: 函数结尾未找到')
        return 1
    end_idx += len(end_marker)

    NEW = """    # ═══ 🔴 S758 改为**纯探测**：不自己启动（根因见下）═══
    # ## 死因确认（S757 实测，日志 121 行 / 多个 PID）
    # ```
    # 服务器被**反复杀死并重建**，但日志里**没有** `serve_forever-err`
    # ⇒ 不是异常退出 ⇒ **内核级杀死**
    # ```
    # ## 根因（AGENTS.md 已写明，`chrome_tree` 的兜底）
    # ```
    # `CreateJobObjectW` + `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
    # + `AssignProcessToJobObject`（不要求是 job 的创建子进程）
    # ⇒ 父进程一死 ⇒ 内核关闭 job 最后一个句柄 ⇒ **job 内所有进程被杀光**
    # ⇒ 我的服务器被 assign 进探针的 job ⇒ 探针退出时被杀
    # ⇒ DETACHED **不阻止**（它只脱离进程树/控制台，不脱离 **Job**）
    # ⇒ `CREATE_BREAKAWAY_FROM_JOB` 本机被拒（AGENTS.md：WinError 5）
    # ```
    # ## 而"手动/外层启动"可行（S756 已验证）
    # ```
    # `python -c "subprocess.Popen(...)"` 外层 python **立即退出**
    # ⇒ 服务器成**孤儿**、没被 assign 进任何 job
    # ⇒ 实测活了 **65 次心跳（~325s）**，跑完前 8 步 rc=0 ✅
    # ```
    # ## ⇒ 所以这里只探测，不启动；启动交给 start_server_once.py
    if _alive():
        return None, True
    print('[S758] 服务器不可达 ⇒ 请先执行：', flush=True)
    print('        py -3 scripts/diag/start_server_once.py %d' % port,
          flush=True)
    return None, False"""

    t = t[:idx] + NEW + t[end_idx:]

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK wf16 md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())