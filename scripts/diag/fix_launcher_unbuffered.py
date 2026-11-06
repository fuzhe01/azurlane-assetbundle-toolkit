#!/usr/bin/env python3
"""§369 修启动器：加 `-u`（unbuffered），否则 detach 后日志长时间空白。

## 缺陷（本轮实测）
```
启动 --sample suweiaitongmeng_3 后 45 秒，.diag/cv_all.log **仍是 0 字节**
而进程在跑（1 个 python）
⇒ stdout 被缓冲 ⇒ **无法区分「慢」和「死」**
```

技能 `windows-long-running-batch-detach` 规则 6 明确要求：
```
长跑必须可重入、按条目推进，每条 print(..., flush=True)
没有 flush，脱离后日志会长时间空着，你就无法区分「慢」和「死」
```

## 修法（两层）
```
① 启动器加 `-u`（Python unbuffered）—— 一行解决全部 print
② 环境加 PYTHONIOENCODING=utf-8（Start-Process 重定向默认按 GBK 写，
   任何非 ASCII print 会 UnicodeEncodeError，把正常跑完记成失败）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\start_cv_export_detached.py'


def main():
    t = io.open(P, encoding='utf-8', newline='').read()
    changed = 0

    # ① 加 -u
    old = "[PY, SCRIPT]"
    if old in t:
        t = t.replace(old, "[PY, '-u', SCRIPT]")
        n = t.count("[PY, '-u', SCRIPT]")
        print(f'✅ 已给 {n} 处启动加 -u')
        changed += n

    # ② 环境加 PYTHONIOENCODING
    marker = "env = {k: v for k, v in os.environ.items() if k.upper() not in DROP_ENV}"
    if marker in t and 'PYTHONIOENCODING' not in t:
        t = t.replace(
            marker,
            marker + "\n    # 🔴 §369：重定向默认按本地代码页写，非 ASCII print 会 UnicodeEncodeError\n"
                     "    #    ⇒ 强制 UTF-8（技能 windows-long-running-batch-detach 的「编码硬约束」）\n"
                     "    env['PYTHONIOENCODING'] = 'utf-8'")
        print('✅ 已加 PYTHONIOENCODING=utf-8')
        changed += 1

    if not changed:
        print('⊘ 无需改')
        return 0
    io.open(P, 'w', encoding='utf-8', newline='').write(t)
    print(f'总改动 {changed} 处')
    return 0


if __name__ == '__main__':
    sys.exit(main())