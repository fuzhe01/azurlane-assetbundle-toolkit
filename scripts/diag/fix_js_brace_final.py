#!/usr/bin/env python3
"""S488 删掉 JS 第 231 行那个多余的 `}`（`if(hi>=0){` 被闭合了两次）。"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
Q3 = chr(34) * 3


def node_check(path):
    r = subprocess.run([NODE, '--check', path], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=90,
                       creationflags=0x08000000)
    return r.returncode == 0, (r.stderr or '').strip()


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in src else '\n'
    lines = src.split(nl)

    # 定位 JS 块（`JS = r"""` 到结束）
    a = b = None
    for i, l in enumerate(lines):
        if 'JS = r' in l and Q3 in l:
            a = i
            break
    if a is None:
        print('FAIL: cannot find JS block start')
        return 1
    for j in range(a + 1, len(lines)):
        if Q3 in lines[j]:
            b = j
            break
    if b is None:
        print('FAIL: cannot find JS block end')
        return 1
    print('JS 块: 文件 L%d..L%d' % (a + 1, b + 1))

    js_lines = lines[a + 1:b]
    # 找 `out.endScale=` 之前的连续 `}`
    tgt = None
    for k, l in enumerate(js_lines):
        if 'out.endScale=' in l:
            # 往上收集连续 `}`
            m = k - 1
            run = []
            while m >= 0 and js_lines[m].strip() == '}':
                run.append(m)
                m -= 1
            print('endScale 之前连续 `}`: JS 行 %s'
                  % [x + 1 for x in run])
            if len(run) >= 2:
                tgt = run[0]     # 最靠下（离 endScale 最近）的那个是多余的
            break
    if tgt is None:
        print('FAIL: cannot identify redundant brace')
        return 1

    print('删除 JS 第 %d 行: %r' % (tgt + 1, js_lines[tgt]))
    del js_lines[tgt]

    new = nl.join(lines[:a + 1] + js_lines + lines[b:])
    io.open(P, 'w', encoding='utf-8', newline='').write(new)
    print('已写回')

    # 立即用 node 复检
    js = '\n'.join(js_lines)
    tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag', 'chk_after.js')
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
    ok, err = node_check(tmp)
    print('node --check: %s' % ('✅ 合法' if ok else '❌ ' + err[:300]))
    try:
        os.remove(tmp)
    except OSError:
        pass
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())