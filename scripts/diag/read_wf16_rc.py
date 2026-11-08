#!/usr/bin/env python3
"""S726 查 WF-16 的退出码契约与恒红项处理。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S726 wf16_regression.py 的退出码与步骤表')
    print('=' * 92)
    pats = ('sys.exit', 'return 1', 'return 2', 'return 3', 'rc=', 'exit code',
            'ENV_SKIP', 'env_skip', 'SKIP', 'STEPS', 'skip')
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith('#'):
            continue
        if any(p in l for p in pats):
            print('  %5d | %s' % (i + 1, l[:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())