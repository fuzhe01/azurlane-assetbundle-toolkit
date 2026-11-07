#!/usr/bin/env python3
"""S619 打印行 279 起 try 块的后续内容，定位缺失的 catch。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    m = re.search(r'JS\s*=\s*r"""(.+?)"""', src, re.S)
    js = m.group(1)
    lines = js.split('\n')
    print('=' * 90)
    print('S619 行 279 起的 try 块（找 catch）')
    print('=' * 90)
    for k in range(278, min(345, len(lines))):
        s = lines[k]
        print('%5d | %s' % (k + 1, s[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())