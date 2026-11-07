#!/usr/bin/env python3
"""S563 证实 L2708 的 `_applyListenerChange` 落在注释块内（所以从未执行）。

## 已确证
```
__l2ApplyListenerChange = **undefined**（探针实测）
⇒ 定义那一行根本没被执行 ⇒ 必然在注释块内
```

## 本脚本：逐行扫描 L2400-2820，判定每行的「是否在 /* */ 内」
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S563 L2400-2830 的注释状态扫描')
    print('=' * 88)
    in_block = False
    for k in range(2399, min(2831, len(lines))):
        s = lines[k]
        opened = s.count('/*')
        closed = s.count('*/')
        if opened and not closed:
            print('  /* 开  L%-6d %s' % (k + 1, s.strip()[:88]))
            in_block = True
        if closed and not opened:
            print('  */ 闭  L%-6d %s' % (k + 1, s.strip()[:88]))
            in_block = False
        if opened and closed:
            pass
        # 关键行报告
        if 'const _applyListenerChange' in s or 'const _zoneStateFor' in s \
                or 'const _truthStateFor' in s:
            print('  → 目标 L%-6d in_block=%s  %s'
                  % (k + 1, in_block, s.strip()[:76]))
    print('')
    print('=' * 88)
    print('⇒ 若 in_block=True ⇒ 该定义在注释内 ⇒ 从未执行 ⇒ 我的 S560 白做了')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())