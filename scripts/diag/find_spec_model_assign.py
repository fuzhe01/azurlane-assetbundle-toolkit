#!/usr/bin/env python3
"""S547 找 build_behavior_spec.py 里 model 的赋值处（修归属的依据）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('总行数: %d' % len(lines))
    print('=' * 84)
    print('S547 model 相关赋值')
    print('=' * 84)
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if 'model' in s.lower() and ('=' in s or 'get(' in s or '[' in s):
            print('%5d | %s' % (i, s[:102]))
    return 0


if __name__ == '__main__':
    sys.exit(main())