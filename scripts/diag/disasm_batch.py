#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""disasm_batch.py — 批量反汇编一组方法，输出到文件供人工审阅

## 用法
py -3 scripts/diag/disasm_batch.py --out .diag/disasm_l2dchar.txt \
    0x3B82BFA 0x3B82ECA 0x3B82E3F ...
"""
import os
import subprocess
import sys

R = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    argv = sys.argv[1:]
    out = None
    if '--out' in argv:
        i = argv.index('--out')
        out = argv[i + 1]
        del argv[i:i + 2]
    if not argv:
        print(__doc__)
        return 1

    chunks = []
    for rva in argv:
        p = subprocess.run(
            [sys.executable, os.path.join(R, 'scripts', 'diag', 'disasm_il2cpp.py'),
             rva, '--size', '0x300', '--limit', '220'],
            capture_output=True, text=True, encoding='utf-8', errors='replace')
        chunks.append(p.stdout or p.stderr)

    text = '\n'.join(chunks)
    if out:
        with open(os.path.join(R, out), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print('已写:', out, len(text), 'B')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
