#!/usr/bin/env python3
"""S699 用 archive_guard 安全归档（降行数 + 防覆盖）。

## 本次目标：把 2.5 之后的旧章节（已归档的索引块）清理，或迁一段 72 行的
先看哪段可迁。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')


def main():
    t = io.open(PS, encoding='utf-8', errors='ignore').read().replace('\r\n', '\n')
    lines = t.split('\n')
    print('当前行数: %d' % len(lines))
    print('')
    print('=== 各章节行数（>25 行的候选）===')
    secs = []
    for i, l in enumerate(lines):
        m = re.match(r'^(#{1,4}) (.*)$', l)
        if m:
            secs.append((i, len(m.group(1)), m.group(2)[:50]))
    for k, (i, lv, name) in enumerate(secs):
        end = secs[k + 1][0] if k + 1 < len(secs) else len(lines)
        n = end - i
        if n > 25:
            print('  L%-5d [%d] %-46s %d 行' % (i + 1, lv, name, n))
    return 0


if __name__ == '__main__':
    sys.exit(main())