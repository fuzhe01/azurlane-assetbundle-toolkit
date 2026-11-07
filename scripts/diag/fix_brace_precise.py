#!/usr/bin/env python3
"""S478c 精确修：把 L285/L286 两个连续 `}` 改为按正确缩进的一个。

## 深度追踪的事实（jsL 计数）
```
L246 (jsL) 6 → 5  '}'   else 分支闭合
L247 (jsL) 5 → 4  '}'   **多余**
L248 (jsL) 4 → 3  '}'   if(hi>=0){ 闭合
L251 (jsL) 3 → 0  '}catch…'  try 闭合 + 函数收尾（-3）
⇒ 正确的最小改动：删掉 L247 那一个
```
## 但上一次我删的是 L285（文件行），对应 jsL246 —— 删错了位置
```
⇒ 这次按**缩进 + jsL 位置**双条件定位：
   目标 = `if(hi>=0){` 之前那些 `}` 序列里的**第一个**（即 else 闭合之后的那个）
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
Q3 = chr(34) * 3


def depth_of(js):
    d = 0
    for l in js.split('\n'):
        s = re.sub(r'/\*.*?\*/', '', l)
        s = re.sub(r'//.*$', '', s)
        s = re.sub(r"'[^']*'", "''", s)
        s = re.sub(r'"[^"]*"', '""', s)
        s = re.sub(r'`[^`]*`', '``', s)
        d += (s.count('{') - s.count('}') + s.count('(') - s.count(')')
              + s.count('[') - s.count(']'))
    return d


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in src else '\n'
    all_lines = src.split(nl)
    idx = [k for k, l in enumerate(all_lines) if Q3 in l]
    idx = [k for k in idx if k > 6]
    a, b = idx[0], idx[-1]
    js = all_lines[a + 1:b]
    print('当前深度: %d' % depth_of('\n'.join(js)))

    # 目标：从 `out.headClick.ok = candG.length` 之后开始，收集连续 `}`，
    # 正确结构 = 2 个（else 闭合 4空格 + if(hi>=0) 闭合 2空格）；多一个就删**第一个 4 空格**的
    base = None
    for k, l in enumerate(js):
        if 'out.headClick.ok = candG.length' in l:
            base = k
            break
    if base is None:
        print('FAIL: cannot find ok base line')
        return 1
    run = []
    for m in range(base + 1, min(base + 8, len(js))):
        if js[m].strip() == '}':
            run.append(m)
        elif js[m].strip():
            break
    print('ok 之后的连续 `}`: %s（缩进 %s）'
          % ([m + 1 for m in run],
             [len(js[m]) - len(js[m].lstrip()) for m in run]))
    if len(run) < 2:
        print('FAIL: 期望 ≥2 个连续 `}`，实际 %d' % len(run))
        return 1

    # 深度追踪显示：应保留 2 个（4空格 + 2空格），多出的删掉
    need = 2
    excess = len(run) - need
    print('多余 %d 个' % excess)
    if excess <= 0:
        print('无多余，深度问题在别处')
        return 2

    # 删掉缩进最大的那些（4 空格的 else 闭合只该 1 个）
    removes = run[:excess]
    for m in sorted(removes, reverse=True):
        print('删除 jsL%d: %r' % (m + 1, js[m]))
        del js[m]

    new_js = '\n'.join(js)
    d = depth_of(new_js)
    print('删除后深度: %d %s' % (d, '(OK)' if d == 0 else '(仍不配平)'))

    out = all_lines[:a + 1] + js + all_lines[b:]
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(out))
    print('已写回')
    return 0 if d == 0 else 2


if __name__ == '__main__':
    sys.exit(main())