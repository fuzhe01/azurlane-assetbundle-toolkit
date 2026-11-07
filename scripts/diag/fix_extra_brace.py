#!/usr/bin/env python3
"""S478b 删掉多余的 `}`（L247 那个 -1），恢复括号配平。

## 深度追踪证实的错位
```
L246  6  -1   }        ← else 分支闭合（正确）
L247  5  -1   }        ← **多余**（我在 S475 回退时多留了一个）
L248  4  -1   }        ← if(hi>=0){ 的闭合（正确）
L251  1  -3   }catch   ← try 闭合 + 函数收尾（正确）
⇒ 最终深度 **1**（应为 0）⇒ JS 语法错 ⇒ `EVALERR Uncaught`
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
    if len(idx) < 2:
        print('FAIL: cannot locate JS block')
        return 1
    a, b = idx[0], idx[-1]
    js_lines = all_lines[a + 1:b]
    print('JS 块: 文件 L%d..L%d（%d 行）  当前深度 %d'
          % (a + 2, b, len(js_lines), depth_of('\n'.join(js_lines))))

    # 找 `out.headClick.ok` 之后的连续 `}` 序列，删掉多余的一个
    # 特征：`} else {` 块闭合后紧跟两个单独 `}`，其中第一个多余
    target = None
    for k in range(len(js_lines) - 1, 0, -1):
        s = js_lines[k].strip()
        if s == '}catch(e){ return ' + chr(39) + 'ERR ' + chr(39) + '+(e.message||e); }})':
            # 往上找连续 `}`（含仅 `} ` 或 `}   `）
            run = []
            j = k - 1
            while j >= 0 and js_lines[j].strip() == '}':
                run.append(j)
                j -= 1
            # run 里靠后的那些是 try/if 的收尾；多余的通常是紧邻 ok 判据之后那个
            if len(run) >= 3:
                target = run[0]      # 最后一个（最靠近 catch）之前的第一个 = run[0]
                print('候选删除：jsL%d（文件 L%d）' % (run[0] + 1, a + 2 + run[0]))
            break

    if target is None:
        # 退路：找 "out.headClick.ok" 之后第一个独立 '}' 且其下也是 '}'
        for k in range(len(js_lines) - 1, 0, -1):
            if 'out.headClick.ok' in js_lines[k]:
                for m in range(k + 1, min(k + 8, len(js_lines))):
                    if js_lines[m].strip() == '}' and m + 1 < len(js_lines) \
                       and js_lines[m + 1].strip() == '}':
                        target = m
                        print('候选删除(b)：jsL%d（文件 L%d）'
                              % (m + 1, a + 2 + m))
                        break
                break

    if target is None:
        print('FAIL: cannot identify redundant brace')
        return 1

    del js_lines[target]
    new_js = '\n'.join(js_lines)
    print('删除后深度: %d %s' % (depth_of(new_js),
                                '(OK)' if depth_of(new_js) == 0 else '(仍不配平)'))

    out = all_lines[:a + 1] + js_lines + all_lines[b:]
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(out))
    print('已写回')
    return 0 if depth_of(new_js) == 0 else 2


if __name__ == '__main__':
    sys.exit(main())