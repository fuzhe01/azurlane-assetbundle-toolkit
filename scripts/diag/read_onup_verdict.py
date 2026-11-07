#!/usr/bin/env python3
"""S649 读 onUp 里 costume 与 action 的裁决逻辑（找优先级错误的位置）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S649 onUp 裁决段 L11500-11650')
    print('=' * 92)
    skip = ('//', '*', '/*', '`')
    for k in range(11499, min(11651, len(lines))):
        s = lines[k]
        st = s.strip()
        if not st:
            continue
        if st.startswith(skip):
            continue
        print('  %5d | %s' % (k + 1, s[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())