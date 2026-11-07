#!/usr/bin/env python3
"""S576 查原实现的依赖口径：`__l2ParamExecRef` / `__l2RelFix` 是否存在且可用。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S576 原实现的依赖口径')
    print('=' * 88)
    for key in ('__l2ParamExecRef', '__l2RelFix', '__costumePinsByModel',
                '__l2PSTATE', '__l2ListenerApply', '__l2ListenerApplied'):
        print('\n[%s]' % key)
        n = 0
        for i, l in enumerate(lines):
            if key in l:
                print('  L%-6d %s' % (i + 1, l.strip()[:100]))
                n += 1
                if n >= 6:
                    break
        if not n:
            print('  **零引用**')
    return 0


if __name__ == '__main__':
    sys.exit(main())