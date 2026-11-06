#!/usr/bin/env python3
"""核实 WF-16 第 7 步失败：四张机制表里 COSTUME_DRAG 非空 `['ougen_8']`。

run64 基线第 7 步是**通过**的 ⇒ 这是新引入的。
要先分清是「我的改动」还是「并发会话/归档提交」引入的。
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
TABLES = ('COSTUME_LINK', 'COSTUME_FOLLOW', 'COSTUME_DEFAULT_ON', 'COSTUME_DRAG')


def table_keys(code, name):
    m = re.search(r'const ' + name + r' = \{(.*?)\n\};', code, re.S)
    if not m:
        return None
    body = m.group(1)
    keys = re.findall(r"'([A-Za-z0-9_]+)'\s*:", body)
    return [k for k in keys if not k.islower() or len(k) > 3]


def main():
    code = open(P, encoding='utf-8').read()
    print('=== 当前 HEAD 工作区 ===')
    for n in TABLES:
        k = table_keys(code, n)
        print(f'  {n:<22} {"(未找到)" if k is None else (k[:6] if k else "空")}')

    # git 历史：这些表什么时候变成非空的？
    print('\n=== 追溯 COSTUME_DRAG 的历史（git log -S）===')
    root = os.path.dirname(os.path.dirname(P))
    r = subprocess.run(['git', 'log', '--oneline', '-5', '-S', "COSTUME_DRAG = {",
                        '--', 'gallery_src/index.html'],
                       capture_output=True, text=True, encoding='utf-8', cwd=root)
    print((r.stdout or '(无输出)').strip())

    # 看 run64 那次的版本
    print('\n=== 各提交里 COSTUME_DRAG 的键 ===')
    r2 = subprocess.run(['git', 'log', '--format=%h %s', '-8', '--', 'gallery_src/index.html'],
                        capture_output=True, text=True, encoding='utf-8', cwd=root)
    for line in (r2.stdout or '').strip().split('\n'):
        if not line.strip():
            continue
        h = line.split()[0]
        rr = subprocess.run(['git', 'show', f'{h}:gallery_src/index.html'],
                            capture_output=True, text=True, encoding='utf-8', cwd=root)
        if rr.returncode != 0:
            continue
        k = table_keys(rr.stdout, 'COSTUME_DRAG')
        print(f'  {line[:60]:<60} → {k if k else "空"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())