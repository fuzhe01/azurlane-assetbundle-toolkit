# S428 measure whether the two big tables (curve_nature 63.5MB + motion_curve_sets
# 36.7MB = 100.2MB) are loaded eagerly at page start or lazily.
# This decides stage-5 item "curve table lazy loading": if eager, it is a real 100MB
# cost on EVERY page view and worth fixing; if lazy, no work is needed.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
NAMES = ['motion_curve_sets', 'curve_nature', 'moc3_params', 'costume_params',
         'touchareas', 'motion_chain']


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S428 big-table load strategy (eager vs lazy)')
    print('=' * 78)

    for name in NAMES:
        print('\n--- %s ---' % name)
        found = []
        for i, l in enumerate(lines):
            if name not in l:
                continue
            s = l.strip()
            if s.startswith('*') or s.startswith('//') or s.startswith('/*'):
                continue
            # 只报「加载/解析」相关行
            if any(k in s for k in ('fetch(', 'await ', 'function ', '= await',
                                    'loadJSON', 'load(')):
                found.append((i + 1, s[:100]))
        if not found:
            print('  (no load site found in non-comment code)')
        for ln, txt in found[:8]:
            print('  L%-6d %s' % (ln, txt))

    print('')
    print('=' * 78)
    print('Manual checklist: for each big table, is the load site')
    print('  (a) top-level (runs at page open)  => EAGER => lazy-loading worth doing')
    print('  (b) inside a function called only on model open => LAZY => no work needed')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())