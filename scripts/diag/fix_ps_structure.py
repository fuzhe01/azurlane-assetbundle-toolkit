#!/usr/bin/env python3
"""S602 修正 PROJECT_STATUS 结构：把误插到第 6 节的两段移回 2.10 章末尾。

## 事故
```
record_known_unimpl.py 用 `t.find('\\n### ', idx+10)` 找 2.10 章结束
⇒ 2.10 章内部就有 `### ` 子标题 ⇒ 命中位置错误
⇒ BLOCK 被插进了第 6 节（「接下来的任务」）里
⇒ 表现在：L316「为什么不在本轮修」、L497「待解决（本轮新增）」都挂错了父节点
```

## 修法
```
① 删掉误插的两段
② 追加到 2.10 章末尾（在 L232 `## 3.` 之前）
③ 同时按 AGENTS.md 红线做**归档**（当前 502 行 > 400）
   ⇒ 把 2.5 章（99 行，历史细节最多）迁到 docs/archive/
```
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH = os.path.join(ROOT, 'docs', 'archive')


def main():
    text = io.open(PS, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 定位并抽出「2.10.1」块 与「为什么不在本轮修」块 与「待解决（本轮新增）」块
    def find_range(start_pat, end_pat_list):
        si = None
        for i, l in enumerate(lines):
            if start_pat in l:
                si = i
                break
        if si is None:
            return None
        for i in range(si + 1, len(lines)):
            if any(p in lines[i] for p in end_pat_list):
                return (si, i)
        return (si, len(lines))

    r1 = find_range('#### 2.10.1', ['#### ', '## ', '### 2.', '### 2.'])

    print('2.10.1 块范围: %s' % (r1,))
    # 简单起见：把所有含 "2.10.1" 到下一个 "### " 或 "## " 的区段整段抽出
    si = None
    for i, l in enumerate(lines):
        if '#### 2.10.1' in l:
            si = i
            break
    if si is None:
        print('FAIL: 2.10.1 未找到')
        return 1
    ei = si + 1
    while ei < len(lines):
        if lines[ei].startswith('## ') or lines[ei].startswith('### 2.'):
            break
        ei += 1
    block1 = lines[si:ei]
    print('2.10.1 块: L%d..L%d（%d 行）' % (si + 1, ei, len(block1)))

    # 抽出后删除
    rest = lines[:si] + lines[ei:]

    # 删除「为什么不在本轮修」段（它现在在 6 节里）
    si2 = None
    for i, l in enumerate(rest):
        if '### 为什么不在本轮修（决策记录）' in l:
            si2 = i
            break
    if si2 is not None:
        ei2 = si2 + 1
        while ei2 < len(rest):
            if rest[ei2].startswith('### ') or rest[ei2].startswith('## '):
                break
            ei2 += 1
        print('「为什么」块: L%d..L%d（%d 行）' % (si2 + 1, ei2, ei2 - si2))
        block2 = rest[si2:ei2]
        rest = rest[:si2] + rest[ei2:]
    else:
        block2 = []

    # 删除「待解决（本轮新增）」段（在末尾 10 节）
    si3 = None
    for i, l in enumerate(rest):
        if '### 待解决（本轮新增）' in l:
            si3 = i
            break
    if si3 is not None:
        print('「待解决」块: L%d..末尾' % (si3 + 1))
        rest = rest[:si3]

    # ② 插到 2.10 章末尾（`## 3.` 之前）
    tgt = None
    for i, l in enumerate(rest):
        if l.startswith('## 3. '):
            tgt = i
            break
    if tgt is None:
        print('FAIL: 找不到 ## 3.')
        return 1
    merged = block1 + [''] + block2
    rest[tgt:tgt] = merged
    out = '\n'.join(rest)

    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('OK 结构已修正；行数 %d' % len(out.split('\n')))
    return 0


if __name__ == '__main__':
    sys.exit(main())