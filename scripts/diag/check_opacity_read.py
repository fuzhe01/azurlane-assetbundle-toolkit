#!/usr/bin/env python3
"""S594 查 WF-16 第 9 步的 opacity 读法，与我的量测对比。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    for fn in ('verify_pixel_core.py', 'pixel_verify.py', 'wf16_regression.py'):
        p = os.path.join(ROOT, 'scripts', 'diag', fn)
        if not os.path.isfile(p):
            continue
        lines = io.open(p, encoding='utf-8', errors='ignore').read().split('\n')
        hits = [(i + 1, l.strip()) for i, l in enumerate(lines) if 'opacity' in l]
        if hits:
            print('=' * 80)
            print(fn)
            print('=' * 80)
            for ln, s in hits[:14]:
                print('  L%-6d %s' % (ln, s[:100]))
            print('')
    return 0


if __name__ == '__main__':
    sys.exit(main())