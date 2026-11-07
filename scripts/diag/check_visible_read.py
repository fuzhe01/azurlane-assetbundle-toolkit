#!/usr/bin/env python3
"""S595 查 verify_visible_assert.py 的 opacity / 参数读法。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S595 verify_visible_assert.py 的关键读法')
    print('=' * 88)
    keys = ('opacity', 'drawables', 'max opacity', '回落必须真正到达')
    for k in keys:
        print('\n[%s]' % k)
        for i, l in enumerate(lines):
            if k in l:
                print('  L%-6d %s' % (i + 1, l.strip()[:100]))
                break
    return 0


if __name__ == '__main__':
    sys.exit(main())