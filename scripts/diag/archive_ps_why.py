#!/usr/bin/env python3
"""S624 再迁 32 行（「为什么不在本轮修」决策记录）到 archive，把 403 降到 400 以内。"""
import hashlib
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH_DIR = os.path.join(ROOT, 'docs', 'archive')
ARCH = os.path.join(ARCH_DIR,
                    'PROJECT_STATUS_change通道为何不在本轮修_20261108.md')


def main():
    raw = io.open(PS, encoding='utf-8', newline='').read()
    md5_before = hashlib.md5(raw.encode('utf-8')).hexdigest()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')
    print('起始行数: %d' % len(lines))

    si = None
    for i, l in enumerate(lines):
        if l.startswith('### 为什么不在本轮修'):
            si = i
            break
    if si is None:
        print('FAIL: 段未找到')
        return 1
    ei = si + 1
    while ei < len(lines):
        if lines[ei].startswith('### ') or lines[ei].startswith('## '):
            break
        ei += 1
    print('段: L%d..L%d（%d 行）' % (si + 1, ei, ei - si))

    block = lines[si:ei]
    nonempty = [l for l in block if l.strip()]

    os.makedirs(ARCH_DIR, exist_ok=True)
    head_nl = ('<!-- 为什么 change 通道不在本轮修 | 原第 %d-%d 行 | '
               '2026-11-08 外迁 -->' % (si + 1, ei))
    io.open(ARCH, 'w', encoding='utf-8', newline='\n').write(
        head_nl + '\n\n' + '\n'.join(block) + '\n')

    idx = ('### 为什么不在本轮修（决策记录）→ 详见 '
           '[docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md]'
           '(docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md)')
    lines[si:ei] = [idx, '']

    out = '\n'.join(lines)
    raw2 = io.open(PS, encoding='utf-8', newline='').read()
    if hashlib.md5(raw2.encode('utf-8')).hexdigest() != md5_before:
        print('FAIL: 并发修改')
        return 2
    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('主文档新行数: %d' % len(out.split('\n')))

    newps = io.open(PS, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    arch = io.open(ARCH, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    combined = newps + '\n' + arch
    miss = [l for l in nonempty if l not in combined]
    print('① 逐行核对缺失: %d' % len(miss))

    refs = re.findall(r'\[[^\]]+\]\(([^)]+)\)', newps)
    broken = [r for r in refs if not r.startswith('http')
              and not os.path.exists(os.path.join(ROOT, r))]
    print('③ 引用断链: %d %s' % (len(broken), broken[:3]))
    return 0


if __name__ == '__main__':
    sys.exit(main())