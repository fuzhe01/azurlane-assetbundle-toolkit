#!/usr/bin/env python3
"""核实 index.html 当前状态：§311/§312 的改动是否还在（并发会话可能覆盖）。"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

CHECKS = {
    "on('afterMotionUpdate', stateApply)": "§311 新落点",
    "on('beforeModelUpdate', stateApply)": "§311 旧落点（应为 0）",
    "让路条件去掉": "§312 注释",
    "if(inAction && _curveSet": "§312 旧条件（应为 0）",
    "if(_curveSet && _curveSet.has(String(k)))": "§312 新条件",
}


def main():
    b = io.open(P, 'rb').read()
    t = b.decode('utf-8')
    print(f'md5: {hashlib.md5(b).hexdigest()}')
    print(f'行数: {len(t.split(chr(10)))}')
    print(f'mtime: {os.path.getmtime(P)}')
    print()
    for k, label in CHECKS.items():
        print(f'  {label:<26} {t.count(k)}')
    print()
    r = subprocess.run(['git', 'status', '--short', 'gallery_src/index.html'],
                       capture_output=True, text=True, encoding='utf-8', cwd=os.path.dirname(os.path.dirname(P)))
    print('git status:', (r.stdout or '').strip() or '干净')
    return 0


if __name__ == '__main__':
    sys.exit(main())