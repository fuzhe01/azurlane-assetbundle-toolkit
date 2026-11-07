#!/usr/bin/env python3
"""S598 用 git HEAD 版本对比，定位我破坏的结构。"""
import io
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    head = subprocess.run(['git', 'show', 'HEAD:gallery_src/index.html'],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding='utf-8', errors='replace',
                          creationflags=0x08000000).stdout
    cur = io.open(ROOT + r'\gallery_src\index.html', encoding='utf-8',
                  errors='ignore').read()
    hl = head.split('\n')
    cl = cur.split('\n')
    print('HEAD 行数: %d   当前: %d   差 %+d' % (len(hl), len(cl), len(cl) - len(hl)))

    # 找 HEAD 里被 if(idleSet.has(g)) 包住的通道1块
    print('')
    print('=' * 88)
    print('HEAD 里的通道 1 发送块（原始结构）')
    print('=' * 88)
    for i, l in enumerate(hl):
        if '_listenerApplyFor(1,' in l:
            for k in range(max(0, i - 8), min(i + 6, len(hl))):
                s = hl[k]
                print('  L%d [%d] %s' % (k + 1, len(s) - len(s.lstrip()), s.strip()[:96]))
            break
    return 0


if __name__ == '__main__':
    sys.exit(main())