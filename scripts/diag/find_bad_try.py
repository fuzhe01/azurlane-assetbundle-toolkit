#!/usr/bin/env python3
"""S618 在 Python 侧提取 interact_verify 的 JS 块，找「try 无 catch」的位置。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    m = re.search(r'JS\s*=\s*r"""(.+?)"""', src, re.S)
    if not m:
        print('FAIL: JS 块未找到')
        return 1
    js = m.group(1)
    lines = js.split('\n')
    print('JS 块行数: %d' % len(lines))

    # 逐行扫描：每遇到 try{ 记录位置，往后找 15 行内是否有 catch/finally
    bad = []
    for i, l in enumerate(lines):
        if 'try{' in l:
            seg = ' '.join(lines[i:i + 15])
            if ('catch' not in seg) and ('finally' not in seg):
                bad.append((i + 1, l.strip()[:90]))
    print('\n可疑 try（15 行内无 catch/finally）: %d 处' % len(bad))
    for ln, s in bad[:12]:
        print('  行%-5d %s' % (ln, s))
        # 打印上下文
        for k in range(max(0, ln - 3), min(ln + 6, len(lines))):
            print('        %5d | %s' % (k + 1, lines[k][:100]))
        print('')
    return 0


if __name__ == '__main__':
    sys.exit(main())