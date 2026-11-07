#!/usr/bin/env python3
"""S663 读 S661 之后的完整分流（cb=null 后动作为何没播）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    skip = ('//', '*', '/*', '`')
    print('=' * 92)
    print('S663 S661 之后的分流（L11690-11770）')
    print('=' * 92)
    for k in range(11689, min(11771, len(lines))):
        s = lines[k]
        st = s.strip()
        if not st:
            continue
        if st.startswith(skip):
            continue
        print('  %5d | %s' % (k + 1, s[:102]))
    return 0


if __name__ == '__main__':
    sys.exit(main())