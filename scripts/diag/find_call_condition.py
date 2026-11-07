#!/usr/bin/env python3
"""S575 找 L4418 调用点的外层条件（为什么原实现计数恒 0）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S575 L4300-4425 的控制流骨架（只看缩进<=8 的关键行）')
    print('=' * 92)
    for k in range(4299, min(4426, len(lines))):
        s = lines[k]
        st = s.strip()
        if not st:
            continue
        ind = len(s) - len(s.lstrip())
        if ind <= 8 and (st.startswith('if(') or st.startswith('if (')
                         or st.startswith('for(') or st.startswith('}else')
                         or st.startswith('try{') or st.startswith('}catch')
                         or st.startswith('const ') or st.startswith('let ')
                         or st.startswith('_listenerApplyFor')
                         or st.startswith('if(typeof')):
            print('%5d [%d] %s' % (k + 1, ind, st[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())