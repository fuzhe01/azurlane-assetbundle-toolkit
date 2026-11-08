#!/usr/bin/env python3
"""S762 停止孤儿服务器（审核 P0：孤儿必须可清理，否则成泄漏源）。

## 为什么必须有
```
`start_server_once.py` 故意造**孤儿进程**（逃出探针框架的 Job Object）
⇒ 而"实测活 325 秒"是**被内存压力杀掉的**，不是主动清理
⇒ 若无内存压力 ⇒ **它会永久活着** ⇒ 成为第 N 个泄漏源
⇒ 必须提供显式停止手段
```

## 用法
```
py -3 scripts/diag/stop_server.py          # 默认停 8778 上记录的 PID
py -3 scripts/diag/stop_server.py 8777
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PID_DIR = os.path.join(ROOT, '.diag')


def pid_path(port):
    return os.path.join(PID_DIR, 'serve_robust_%d.pid' % port)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8778
    p = pid_path(port)
    if not os.path.isfile(p):
        print('无 PID 记录（%s）⇒ 可能已停止' % p.replace(ROOT + os.sep, ''))
        return 0
    try:
        info = json.load(open(p, encoding='utf-8'))
    except Exception as e:
        print('PID 文件损坏: %s' % e)
        return 1
    pid = info.get('pid')
    if not pid:
        print('PID 文件无 pid 字段')
        return 1
    import subprocess
    r = subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                       capture_output=True, text=True,
                       creationflags=0x08000000)
    print('taskkill PID=%s ⇒ rc=%s %s'
          % (pid, r.returncode, (r.stdout or r.stderr or '').strip()[:80]))
    # 回读确认（判据落在回读，不落 taskkill 退出码）
    import time
    time.sleep(1.0)
    alive = _pid_alive(pid)
    print('回读: PID=%s %s' % (pid, '仍存活 ❌' if alive else '已停止 ✅'))
    if not alive:
        try:
            os.remove(p)
            print('已删除 PID 文件')
        except Exception:
            pass
    return 0 if not alive else 1


def _pid_alive(pid):
    import subprocess
    r = subprocess.run(
        ['powershell', '-NoProfile', '-Command',
         '$p=Get-Process -Id %d -ErrorAction SilentlyContinue;'
         'if($p){1}else{0}' % int(pid)],
        capture_output=True, text=True, creationflags=0x08000000)
    return (r.stdout or '').strip() == '1'


if __name__ == '__main__':
    sys.exit(main())
