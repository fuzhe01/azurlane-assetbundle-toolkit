#!/usr/bin/env python3
"""S703 定位 onUp 的最外层 catch（吞掉 S665 TypeError 的那个）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    si = None
    for i, l in enumerate(lines):
        if 'const onUp=e=>' in l:
            si = i
            break
    if si is None:
        print('FAIL: onUp 未找到')
        return 1
    print('onUp 起始 L%d' % (si + 1))
    print('')
    print('=== onUp 范围内的 catch / try（前 40 个）===')
    n = 0
    for i in range(si, min(si + 1000, len(lines))):
        st = lines[i].strip()
        if 'catch' in st or re.search(r'\btry\s*\{', st):
            kind = 'catch' if 'catch' in st else 'try'
            print('  %-6s L%-6d %s' % (kind, i + 1, st[:82]))
            n += 1
            if n >= 40:
                break
    return 0


if __name__ == '__main__':
    sys.exit(main())