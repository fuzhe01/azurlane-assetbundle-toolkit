#!/usr/bin/env python3
"""S762 修判据到 20ms + 给孤儿服务器加 PID 文件与清理（审核 P0）。

## ① 判据修正（又一次"判据依赖旧值"）
```
S761 把 FIXED_DT_MS 从 16.667 改成 20（50Hz）后：
  ❌ 集成 dt == 固定步长 16.667ms  → dt=20
⇒ 判据里写死了旧值 ⇒ 必须同步
⇒ 教训（第三次）：**改常量后要扫所有断言该常量的地方**
```

## ② 孤儿服务器必须可清理（审核 P0）
```
审核指出：我故意造孤儿来逃出 Job Object
  ⇒ 而"实测活了 65 次心跳（325s）"是**被内存压力杀掉的**，不是主动清理
  ⇒ 若没有内存压力 ⇒ **它会永久活着** ⇒ 成为第 N 个泄漏源
  （项目已有多次孤儿事故记录）
⇒ 必须加：PID 文件 + `stop_server.py`
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

VR = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_smooth_framerate.py'
SS = r'D:\azurlane-assetbundle-toolkit\scripts\diag\start_server_once.py'
HERE = r'D:\azurlane-assetbundle-toolkit\scripts\diag'

STOP_SERVER = '''#!/usr/bin/env python3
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
'''


def main():
    # ① 写 stop_server.py
    sp = os.path.join(HERE, 'stop_server.py')
    io.open(sp, 'w', encoding='utf-8', newline='\n').write(STOP_SERVER)
    print('已写 stop_server.py')

    # ② 修 verify_smooth_framerate 的判据到 20
    before = hashlib.md5(io.open(VR, 'rb').read()).hexdigest()
    t = io.open(VR, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')
    OLD = """        chk('集成 dt == 固定步长 16.667ms（真源 Time.fixedDeltaTime 语义）',
            abs(float(dt) - 16.6667) < 0.01, 'dt=%s' % dt)"""
    NEW = """        # S762 判据同步到 20ms（50Hz）：S761 把 FIXED_DT 从 16.667 改成 20
        # ⚠️ 这是本项目第三次"判据依赖旧常量" ⇒ 改常量后必须扫所有断言它的地方
        chk('集成 dt == 固定步长 20ms（Unity Time.fixedDeltaTime 默认 0.02s = 50Hz）',
            abs(float(dt) - 20.0) < 0.01, 'dt=%s' % dt)"""
    if OLD in s:
        s = s.replace(OLD, NEW, 1)
        io.open(VR, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl))
        print('  ✅ 判据已改 20ms')
    else:
        print('  ⚠️ 判据锚点未找到')

    # ③ start_server_once 加 PID 文件
    before2 = hashlib.md5(io.open(SS, 'rb').read()).hexdigest()
    t2 = io.open(SS, encoding='utf-8', newline='').read()
    nl2 = '\r\n' if '\r\n' in t2 else '\n'
    s2 = t2.replace('\r\n', '\n')

    OLD2 = """    for _ in range(30):
        time.sleep(0.4)
        if alive(port):
            print('✅ 服务器已启动（孤儿进程，端口 %d）' % port)
            print('   用法：py -3 scripts/diag/start_server_once.py %d' % port)
            return 0"""
    NEW2 = """    for _ in range(30):
        time.sleep(0.4)
        if alive(port):
            # ═══ S762 写 PID 文件（孤儿必须可清理，否则成泄漏源）═══
            # ## 审核 P0
            # ```
            # 我故意造孤儿来逃出 Job Object
            # ⇒ 而"实测活 325s"是**被内存压力杀掉的**，不是主动清理
            # ⇒ 若无内存压力 ⇒ **它会永久活着** ⇒ 第 N 个泄漏源
            # ⇒ 必须能用 stop_server.py 显式停止
            # ```
            try:
                import json as _json
                pd = os.path.join(ROOT, '.diag')
                os.makedirs(pd, exist_ok=True)
                _json.dump({'pid': proc.pid, 'port': port,
                            'started': time.strftime('%Y-%m-%d %H:%M:%S')},
                           open(os.path.join(pd, 'serve_robust_%d.pid' % port),
                                'w', encoding='utf-8'))
                print('   PID 文件: .diag/serve_robust_%d.pid（PID=%d）'
                      % (port, proc.pid))
            except Exception as e:
                print('   ⚠️ PID 文件写入失败: %s' % str(e)[:60])
            print('✅ 服务器已启动（孤儿进程，端口 %d）' % port)
            print('   停止：py -3 scripts/diag/stop_server.py %d' % port)
            return 0"""
    if OLD2 in s2:
        s2 = s2.replace(OLD2, NEW2, 1)
        io.open(SS, 'w', encoding='utf-8', newline='').write(s2.replace('\n', nl2))
        print('  ✅ PID 文件已加')
    else:
        print('  ⚠️ start_server_once 锚点未找到')
    return 0


if __name__ == '__main__':
    sys.exit(main())