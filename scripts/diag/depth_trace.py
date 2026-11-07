#!/usr/bin/env python3
"""S478 逐行打印深度，找出从哪一行开始不配平（不配平的真因）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
Q3 = chr(34) * 3


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    all_lines = src.split('\n')
    idx = [k for k, l in enumerate(all_lines) if Q3 in l]
    idx = [k for k in idx if k > 6]
    js = '\n'.join(all_lines[idx[0] + 1:idx[-1]])
    lines = js.split('\n')

    depth = 0
    print('%-6s %-6s %-6s %s' % ('jsL', 'depth', 'delta', 'text'))
    print('-' * 100)
    for k, l in enumerate(lines, 1):
        s = re.sub(r'/\*.*?\*/', '', l)
        s = re.sub(r'//.*$', '', s)
        # 去字符串（避免中文/括号在字符串里干扰）
        s = re.sub(r"'[^']*'", "''", s)
        s = re.sub(r'"[^"]*"', '""', s)
        s = re.sub(r'`[^`]*`', '``', s)
        d = (s.count('{') - s.count('}') + s.count('(') - s.count(')')
             + s.count('[') - s.count(']'))
        depth += d
        if k >= 150 and k <= 260:
            mark = '  <<<' if d != 0 else ''
            print('%-6d %-6d %-6d %s%s' % (k, depth, d, l.strip()[:74], mark))
    print('-' * 100)
    print('最终深度: %d' % depth)
    return 0


if __name__ == '__main__':
    sys.exit(main())