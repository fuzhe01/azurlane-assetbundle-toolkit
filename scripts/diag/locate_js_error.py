#!/usr/bin/env python3
"""S486 精确定位 `Missing catch or finally after try` 的行（用 node --check 拿真实行号）。"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
Q3 = chr(34) * 3


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    lines = src.split('\n')
    idx = [k for k, l in enumerate(lines) if Q3 in l]
    idx = [k for k in idx if k > 6]
    a, b = idx[0], idx[-1]
    js = '\n'.join(lines[a + 1:b])
    tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag', 'chk_full.js')
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
    r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=90,
                       creationflags=0x08000000)
    print('node --check rc=%d' % r.returncode)
    err = (r.stderr or '').strip()
    print(err[:800])
    # 从 stderr 抽行号
    import re
    m = re.search(r'chk_full\.js:(\d+)', err)
    if m:
        ln = int(m.group(1))
        print('\n=== JS 第 %d 行附近 ===' % ln)
        jl = js.split('\n')
        for k in range(max(0, ln - 12), min(ln + 4, len(jl))):
            mark = '  <<<' if k == ln - 1 else ''
            print('%5d | %s%s' % (k + 1, jl[k][:100], mark))
    try:
        os.remove(tmp)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())