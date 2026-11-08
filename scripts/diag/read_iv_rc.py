#!/usr/bin/env python3
"""S727 查 interact_verify 的退出码 + headClick 判据（为把几何不可测归到 rc=2）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S727 interact_verify 退出码与 headClick')
    print('=' * 92)
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith('#'):
            continue
        if ('sys.exit' in l or 'bad.append' in l or 'allok' in l
                or 'headClick' in l and ('ok=' in l or 'mode=' in l)
                or 'geom' in l or 'offscreen' in l):
            print('  %5d | %s' % (i + 1, l[:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())