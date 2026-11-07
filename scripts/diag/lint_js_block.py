#!/usr/bin/env python3
"""S477 无 node 也能定位 JS 语法错：检查 interact_verify 里 headClick 段的结构。

## 检查项
```
① 花括号配平（逐行累计）
② 同一作用域内重复 const/let 声明（`first`/`g`/`cand`/`rect`/`st`/`im` 等）
③ 我新增行里的中文全角字符是否混进了代码（JS 字符串外的全角符号会炸）
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
Q3 = chr(34) * 3


def main():
    src = io.open(P, encoding='utf-8', errors='ignore').read()
    # 取第一个 = """ ... """ 块
    all_lines = src.split(chr(10))
    idx = [k for k, l in enumerate(all_lines) if Q3 in l]
    idx = [k for k in idx if k > 6]
    if len(idx) < 2:
        print('FAIL: cannot locate JS block, idx=%s' % idx)
        return 1
    js = chr(10).join(all_lines[idx[0] + 1:idx[-1]])
    lines = js.split('\n')
    print('JS 块 %d 行' % len(lines))

    # ① 花括号配平
    depth = 0
    bad = []
    for k, l in enumerate(lines, 1):
        # 去掉字符串与注释（粗略）
        s = re.sub(r'//.*$', '', l)
        s = re.sub(r"'[^']*'", "''", s)
        s = re.sub(r'"[^"]*"', '""', s)
        d0 = depth
        depth += s.count('{') - s.count('}')
        depth += s.count('(') - s.count(')')
        depth += s.count('[') - s.count(']')
        if depth < 0 and not bad:
            bad.append((k, depth, l.strip()[:80]))
    print('结束深度: %d %s' % (depth, '(应为 0)' if depth == 0 else '← **不配平**'))
    for k, d, txt in bad:
        print('  首个负深度 L%d (depth=%d): %s' % (k, d, txt))

    # ② 重复声明
    print('')
    seen = {}
    decl = re.compile(r'^\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)')
    multi = re.compile(r'^\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*[^,]+,\s*([A-Za-z_$][\w$]*)')
    for k, l in enumerate(lines, 1):
        m = decl.match(l)
        if not m:
            continue
        names = [m.group(1)]
        m2 = multi.match(l)
        if m2:
            names.append(m2.group(2))
        for nm in names:
            seen.setdefault(nm, []).append(k)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    if dup:
        print('重复声明（同块内 ≥2 次）：')
        for k, v in sorted(dup.items()):
            print('  %-14s 行 %s' % (k, v))
    else:
        print('无重复声明')

    # ③ 全角字符（代码行里）
    print('')
    fw = []
    for k, l in enumerate(lines, 1):
        s = re.sub(r'/\*.*?\*/', '', l)
        s = re.sub(r'//.*$', '', s)
        s = re.sub(r"'[^']*'", "''", s)
        s = re.sub(r'"[^"]*"', '""', s)
        # 中文/全角出现在代码里
        for ch in s:
            if '\u4e00' <= ch <= '\u9fff' or ch in '（）；，。：　':
                fw.append((k, ch, l.strip()[:70]))
                break
    if fw:
        print('代码行含中文/全角（可能炸）：%d 处' % len(fw))
        for k, ch, txt in fw[:8]:
            print('  L%-5d %r  %s' % (k, ch, txt))
    else:
        print('代码行无中文/全角')
    return 0


if __name__ == '__main__':
    sys.exit(main())