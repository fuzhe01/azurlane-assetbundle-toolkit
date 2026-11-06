#!/usr/bin/env python3
"""§365 修导出启动器：`Start-Process` 带重定向必然失败（审核精确复现）。

用法
  py -3 scripts/diag/start_cv_export_detached.py                 # 全量 --all --jobs 4
  py -3 scripts/diag/start_cv_export_detached.py --sample kubo_2 # 按需导出（已实测有效）

## 缺陷（审核实测，我接受）
```
.diag/cv_all.log  : **0 字节**
.diag/cv_all.pid  : **不存在**
CV2 包数          : 141 / 2795（与 2 小时前**完全相同**）
最新包 mtime      : 2026-11-06 21:52（没变）
⇒ **`--all` 从来没启动成功**，141 包是上一轮被 DSH 杀掉那份的残留

直接跑本脚本（旧版）：
  returncode: 2
  err: Start-Process : Item has already been added.
       Key in dictionary: 'NO_PROXY'  Key being added: 'no_proxy'
```

## 根因（审核的最小对照实验，决定性）
```
A. Start-Process 不带重定向                                        → ✅ 成功
B. Start-Process 带 -RedirectStandardOutput/-Error + -WorkingDirectory → ❌ NO_PROXY 冲突
⇒ 只有「带重定向」分支触发：PowerShell 在该分支重建环境字典（大小写不敏感），
  而环境里有 HTTPS_PROXY/HTTP_PROXY/NO_PROXY 三个大写键，PowerShell 又注入小写同名
  ⇒ ArgumentException
```

## 修法（不经 PowerShell，直接 Win32 creationflags）
```
DETACHED_PROCESS            0x00000008  脱离控制台
CREATE_NEW_PROCESS_GROUP    0x00000200
CREATE_BREAKAWAY_FROM_JOB   0x01000000  ★ 脱离父 job（DSH 重启才杀不到它）
+ 过滤 proxy 环境变量（避免同类大小写冲突）
+ stdout/stderr 各指独立文件
```
⚠️ 审核实测：用 `--sample kubo_2` 验证过这条方案能真跑起来
   （rc=0、43 文件、674 字节日志），所以机制成立。
"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PY = sys.executable
SCRIPT = os.path.join(ROOT, 'scripts', 'extract_cv_voice.py')
LOG = os.path.join(ROOT, '.diag', 'cv_all.log')
ERR = os.path.join(ROOT, '.diag', 'cv_all.err')
PIDF = os.path.join(ROOT, '.diag', 'cv_all.pid')

DETACHED = 0x00000008
NEWGRP = 0x00000200
BREAKAWAY = 0x01000000
DROP_ENV = ('HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'ALL_PROXY')


def existing():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='py.exe'\" | "
          "Where-Object { $_.CommandLine -like '*extract_cv_voice*' } | "
          "Select-Object -ExpandProperty ProcessId")
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=60)
        return [x for x in (r.stdout or '').split() if x.strip().isdigit()]
    except Exception:
        return []


def main():
    tail = sys.argv[1:] if len(sys.argv) > 1 else ['--all', '--jobs', '4']

    alive = existing()
    if alive:
        print(f'⊘ 已有导出进程在跑: PID {alive}')
        # ★ 审核指出：alive 分支也要写 PID，否则「已在跑」与「启动失败」外部无法区分
        with open(PIDF, 'w') as f:
            f.write('\n'.join(alive))
        return 0

    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.upper() not in DROP_ENV}
    # 🔴 §369：重定向默认按本地代码页写，非 ASCII print 会 UnicodeEncodeError
    #    ⇒ 强制 UTF-8（技能 windows-long-running-batch-detach 的「编码硬约束」）
    env['PYTHONIOENCODING'] = 'utf-8'

    flags = DETACHED | NEWGRP | BREAKAWAY
    lo = open(LOG, 'w', encoding='utf-8')
    le = open(ERR, 'w', encoding='utf-8')
    try:
        p = subprocess.Popen([PY, '-u', SCRIPT] + tail, cwd=ROOT, env=env,
                             creationflags=flags, stdout=lo, stderr=le,
                             close_fds=True)
        mode = 'breakaway'
    except OSError as e:
        lo.close(); le.close()
        print(f'⚠️ breakaway 被父 job 拒绝（{e}）⇒ 降级为不带 breakaway')
        lo = open(LOG, 'w', encoding='utf-8')
        le = open(ERR, 'w', encoding='utf-8')
        p = subprocess.Popen([PY, '-u', SCRIPT] + tail, cwd=ROOT, env=env,
                             creationflags=DETACHED | NEWGRP, stdout=lo, stderr=le,
                             close_fds=True)
        mode = 'no-breakaway（DSH 重启会杀掉它）'
    lo.close(); le.close()

    with open(PIDF, 'w') as f:
        f.write(str(p.pid))
    print(f'✅ 已启动 PID {p.pid}  模式={mode}')
    print(f'   参数 {tail}')
    print(f'   日志 {LOG}')
    print(f'   错误 {ERR}')
    print(f'   PID  {PIDF}')
    return 0


if __name__ == '__main__':
    sys.exit(main())