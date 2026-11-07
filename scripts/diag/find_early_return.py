#!/usr/bin/env python3
"""S564 找 L2314 的 try 块内、L2708 之前的提前 return（导致定义未执行）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S564 L2313-2708 之间缩进<=6 的 return / throw')
    print('=' * 88)
    for k in range(2313, min(2708, len(lines))):
        s = lines[k].strip()
        ind = len(lines[k]) - len(lines[k].lstrip())
        if ind <= 6 and ('return' in s or s.startswith('throw')):
            print('  L%-6d [%d] %s' % (k + 1, ind, s[:96]))
    print('')
    print('=' * 88)
    print('=== L2314 上下文 ===')
    print('=' * 88)
    for k in range(2309, min(2321, len(lines))):
        print('  %5d | %s' % (k + 1, lines[k][:100]))
    return 0


if __name__ == '__main__':
    sys.exit(main())