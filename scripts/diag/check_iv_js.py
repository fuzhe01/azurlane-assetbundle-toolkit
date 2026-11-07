#!/usr/bin/env python3
"""S620 把 interact_verify 的 JS 块导出成文件，用 node --check 定位真实错误。"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'scripts', 'diag', 'interact_verify.py')
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    m = re.search(r'JS\s*=\s*r"""(.+?)"""', src, re.S)
    if not m:
        print('FAIL: JS 块未找到')
        return 1
    js = m.group(1)
    out = os.path.join(ROOT, '.diag', '_iv_js.js')
    io.open(out, 'w', encoding='utf-8', newline='\n').write(js)
    r = subprocess.run([NODE, '--check', out], capture_output=True, text=True,
                       encoding='utf-8', errors='replace',
                       creationflags=0x08000000)
    print('rc=%d' % r.returncode)
    print((r.stderr or '')[:400])
    return 0


if __name__ == '__main__':
    sys.exit(main())