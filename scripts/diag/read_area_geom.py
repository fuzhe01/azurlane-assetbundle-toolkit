#!/usr/bin/env python3
"""S633 定位 ougen_8 判定区「效果不对」的根因：先读 geomOf / ptsOf / rectOf / inView。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S633 判定区几何计算的四个关键函数')
    print('=' * 92)
    for name in ('geomOf', 'ptsOf', 'rectOf', 'inView', '_placeLabel',
                 'areaKind', 'AREA_COL'):
        si = None
        for i, l in enumerate(lines):
            st = l.strip()
            if (('const %s=' % name) in st or ('let %s=' % name) in st
                    or ('function %s(' % name) in st
                    or ('const %s =' % name) in st):
                si = i
                break
        if si is None:
            print('\n[%s] 未找到' % name)
            continue
        print('\n[%s] L%d' % (name, si + 1))
        for k in range(si, min(si + 16, len(lines))):
            print('  %5d | %s' % (k + 1, lines[k][:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())