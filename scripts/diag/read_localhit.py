#!/usr/bin/env python3
"""S645 读 `localHit` 与 `costumeHitAt` 的实现（真实点击的命中入口）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    for name in ('localHit', 'costumeHitAt', 'freshGeo', 'P2V'):
        si = None
        for i, l in enumerate(lines):
            st = l.strip()
            if ('const %s=' % name) in st or ('const %s =' % name) in st \
                    or ('function %s(' % name) in st:
                si = i
                break
        if si is None:
            print('[%s] 未找到' % name)
            continue
        print('[%s] L%d' % (name, si + 1))
        for k in range(si, min(si + 22, len(lines))):
            st = lines[k].strip()
            if st.startswith('*') or st.startswith('/*'):
                continue
            print('  %5d | %s' % (k + 1, lines[k][:104]))
        print('')
    return 0


if __name__ == '__main__':
    sys.exit(main())