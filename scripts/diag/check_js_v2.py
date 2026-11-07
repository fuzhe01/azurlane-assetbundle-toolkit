#!/usr/bin/env python3
"""S487 修正 JS 块提取：JS 是 `JS = r\"\"\"` 到结尾 `\"\"\"`（L78~L312），
不是第一个三引号块。并支持把 JS 包成 node 可检的形式。

## 提取规则（可复用）
```
① 优先找带 `= r\"\"\"` / `= \"\"\"` 且右侧紧跟 JS 特征（`(async`/`(()=>`/`function`）的行
② 从该行之后取到**下一个**三引号行
⇒ 这样不会取到 python docstring
```
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
Q3 = chr(34) * 3


def extract_js_blocks(path):
    src = io.open(path, encoding='utf-8', errors='ignore').read()
    lines = src.split('\n')
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if Q3 in l and ('= r' in l or '= ' in l):
            # 右侧是否紧跟 JS 特征
            rhs = l.split(Q3, 1)[1] if Q3 in l else ''
            nxt = lines[i + 1] if i + 1 < len(lines) else ''
            probe = rhs + nxt
            if any(k in probe for k in ('(async', '(()=>', 'function', 'const ',
                                        'let ', 'var ', 'window.')):
                # 找结束
                j = i + 1
                while j < len(lines) and Q3 not in lines[j]:
                    j += 1
                js = '\n'.join(lines[i + 1:j])
                if rhs.strip():
                    js = rhs.split(Q3)[0] + '\n' + js
                out.append((i + 1, j + 1, js))
                i = j + 1
                continue
        i += 1
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else \
        r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
    blocks = extract_js_blocks(path)
    print('提取到 %d 个 JS 块' % len(blocks))
    bad = 0
    for n, (a, b, js) in enumerate(blocks):
        tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag',
                           'chk_%d_%d.js' % (os.getpid(), n))
        io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
        r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=90,
                           creationflags=0x08000000)
        ok = r.returncode == 0
        print('  块%d (L%d~L%d, %d 字): %s'
              % (n, a, b, len(js), 'OK' if ok else '**FAIL**'))
        if not ok:
            bad += 1
            err = (r.stderr or '').strip()
            print('    %s' % err.replace('\n', '\n    ')[:600])
            m = re.search(r'chk_\d+_\d+\.js:(\d+)', err)
            if m:
                ln = int(m.group(1))
                jl = js.split('\n')
                print('    --- JS 第 %d 行附近 ---' % ln)
                for k in range(max(0, ln - 10), min(ln + 3, len(jl))):
                    mk = ' <<<' if k == ln - 1 else ''
                    print('    %5d | %s%s' % (k + 1, jl[k][:96], mk))
        try:
            os.remove(tmp)
        except OSError:
            pass
    print('')
    print('语法错块数: %d' % bad)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())