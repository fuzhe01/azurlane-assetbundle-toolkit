#!/usr/bin/env python3
"""S474c 提取 interact_verify.py 里的 JS 块，用 node --check 定位语法错误。"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'scripts', 'diag', 'interact_verify.py')

Q3 = chr(34) * 3


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    # 抓 = """ ... """ 形式
    pat = '= ?r?' + Q3 + '(.*?)' + Q3
    blocks = re.findall(pat, src, re.S)
    print('提取到 JS 块: %d' % len(blocks))
    node = None
    for cand in ('node', 'node.exe'):
        try:
            r = subprocess.run([cand, '--version'], capture_output=True, text=True,
                               creationflags=0x08000000)
            if r.returncode == 0:
                node = cand
                break
        except Exception:
            pass
    print('node: %s' % node)
    for i, b in enumerate(blocks):
        fp = os.path.join(ROOT, '.diag', 'chk_intv_%d.js' % i)
        io.open(fp, 'w', encoding='utf-8', newline='').write(b)
        if node:
            r = subprocess.run([node, '--check', fp], capture_output=True, text=True,
                               encoding='utf-8', errors='replace',
                               creationflags=0x08000000)
            status = 'OK' if r.returncode == 0 else 'FAIL'
            print('  块%d (%d 字): %s' % (i, len(b), status))
            if r.returncode != 0:
                err = (r.stderr or '')[:600]
                print('     %s' % err.replace('\n', '\n     '))
        else:
            print('  块%d (%d 字): 无 node，跳过' % (i, len(b)))
    return 0


if __name__ == '__main__':
    sys.exit(main())