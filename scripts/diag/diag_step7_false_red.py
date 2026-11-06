#!/usr/bin/env python3
"""诊断：`check_global_mechanisms.py` 的第 7 步为什么报假红。

## 现象
```
COSTUME_DRAG 实际是空的：
    const COSTUME_DRAG = {
      /* 已清空（2026-11-02）。取证见上，恢复时把下面这行填回：
         'ougen_8': [{ id:'Param373', ... }] */
    };
但 check_global_mechanisms.py 报「✗ COSTUME_DRAG: 非空 ['ougen_8']」
```

## 要查的
```
① strip_comments 是否真的剥掉了这段（call 它本身）
② 若不剥，是哪一步失败（状态机顺序 / 引号处理）
③ 剥完后的 COSTUME_DRAG 块长什么样
```
"""
import importlib.util
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SP = os.path.join(ROOT, 'scripts', 'diag', 'check_global_mechanisms.py')
P = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    src = open(P, encoding='utf-8').read()

    # ① 直接复制 strip_comments 的逻辑（不 import，避免脚本顶部副作用）
    def strip_comments(text):
        out = []
        i = 0
        n = len(text)
        in_str = None
        while i < n:
            c = text[i]
            if in_str:
                out.append(c)
                if c == '\\' and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if c == in_str:
                    in_str = None
                i += 1
                continue
            if c in ('"', "'", '`'):
                in_str = c
                out.append(c)
                i += 1
                continue
            if c == '/' and i + 1 < n and text[i + 1] == '*':
                j = text.find('*/', i + 2)
                if j < 0:
                    break
                out.append('\n' * text.count('\n', i, j))
                i = j + 2
                continue
            if c == '/' and i + 1 < n and text[i + 1] == '/':
                j = text.find('\n', i)
                if j < 0:
                    break
                i = j
                continue
            out.append(c)
            i += 1
        return ''.join(out)

    code = strip_comments(src)
    print(f'原 src {len(src)} 字符 → 剥后 {len(code)} 字符')
    print(f'剥后仍含 "ougen_8": {code.count("ougen_8")} 次')

    # ② 找 COSTUME_DRAG 块
    m = re.search(r'const COSTUME_DRAG = \{(.*?)\n\};', code, re.S)
    if not m:
        print('✗ 剥后找不到 COSTUME_DRAG 块')
    else:
        body = m.group(1)
        print(f'\n剥后 COSTUME_DRAG 块内容（{len(body)} 字符）:')
        print(repr(body[:300]))
        keys = re.findall(r"'([A-Za-z0-9_]+)'\s*:", body)
        keys = [k for k in keys if not k.islower() or len(k) > 3]
        print(f'  提取的键: {keys}')

    # ③ 若剥后仍含，定位 strip 失效的位置
    if 'ougen_8' in (m.group(1) if m else ''):
        idx = src.find("'ougen_8': [{ id:'Param373'")
        print(f'\n源码里该出现位置: {idx}')
        seg = src[max(0, idx - 400):idx + 40]
        print('该处之前的 400 字符（看注释是否真的开始了）:')
        print(repr(seg[-260:]))
    return 0


if __name__ == '__main__':
    sys.exit(main())