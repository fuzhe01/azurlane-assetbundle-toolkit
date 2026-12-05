"""修正对账表里备注含裸 `|` 导致列错位的行。

## 问题
Markdown 表格用 `|` 分列，备注里出现裸 `|`（如「|target-cur| >= rangeOffset/2」）
会把一行切成更多列 ⇒ 解析器取到的状态列错位。

## 修法
把所有笔记字段里的裸 `|` 转成 `\\|`（Markdown 转义）。
只处理表格行里「第 7 列之后」的内容。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
lines = io.open(P, encoding='utf-8').read().split('\n')

out = []
fixed = 0
for ln in lines:
    # 表头、分隔行、非表格行：原样
    if not ln.startswith('|'):
        out.append(ln)
        continue
    if ln.startswith('|---') or ln.startswith('| 真源位置') or ln.startswith('| 指标'):
        out.append(ln)
        continue
    if not ln.startswith('| `L'):
        out.append(ln)
        continue

    # 表格行：用 ` | ` 切，但只在前 6 个分隔处切，剩下的归入第 7 列
    parts = ln.split(' | ')
    if len(parts) <= 7:
        out.append(ln)
        continue
    head = parts[:6]
    tail = ' | '.join(parts[6:])
    # tail 末尾应有一个 ` |`（行尾）
    if tail.endswith(' |'):
        tail = tail[:-2]
    # 把 tail 内部剩余的裸 | 转义（但保留状态列的 `✅` 等格式）
    tail_escaped = tail.replace('|', '\\|')
    newln = ' | '.join(head) + ' | ' + tail_escaped + ' |'
    if newln != ln:
        fixed += 1
    out.append(newln)

io.open(P, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('修正 %d 行' % fixed)
