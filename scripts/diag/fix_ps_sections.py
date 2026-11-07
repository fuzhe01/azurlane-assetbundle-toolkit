#!/usr/bin/env python3
"""S603 把被误挪的三节移回 `## 6. 接下来的任务` 之下。

## 事故链（两轮都错）
```
第一轮（record_known_unimpl.py）：用 `find('\\n### ', ...)` 找 2.10 章尾 ⇒ 命中 2.10 内部子标题
  ⇒ 2.10.1 + 「为什么」被插进第 6 节里
第二轮（fix_ps_structure.py）：抽 2.10.1 时边界判据不严 ⇒ 把第 6 节的三个子节
  （五条待办 / 画廊视觉 / 既有待办）一起"抽"进了 2.10 章末尾
⇒ 净结果：第 6 节空了，2.10 章多了 156 行
```

## 修法
```
把这三节（`### 🔴 2026-11-03 五条 Live2D 待办` / `### ★ 2026-09-29 画廊视觉` /
`### 既有待办`）从当前位置移到 `## 6. 接下来的任务` 之后、
`## 7. 新会话对接指南` 之前。
⇒ 2.10.1 + 「为什么不在本轮修」**留在 2.10 章内**（它们在语义上属于 2.10）
```
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')

MOVERS = ('### 🔴 2026-11-03 五条 Live2D 待办',
          '### ★ 2026-09-29 画廊视觉',
          '### 既有待办')


def main():
    text = io.open(PS, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    print('起始行数: %d' % len(lines))

    # 抽取三节（从各自的 ### 到下一个 ## 或 ### 之前）
    extracted = []
    for pat in MOVERS:
        si = None
        for i, l in enumerate(lines):
            if l.startswith(pat):
                si = i
                break
        if si is None:
            print('  ⚠️ 未找到: %s' % pat[:40])
            continue
        ei = si + 1
        while ei < len(lines):
            if lines[ei].startswith('## ') or lines[ei].startswith('### '):
                break
            ei += 1
        print('  抽出 %-40s L%d..L%d（%d 行）' % (pat[:36], si + 1, ei, ei - si))
        extracted.append(lines[si:ei])

    if not extracted:
        print('FAIL: 一节都没抽到')
        return 1

    # 从原位置删除
    for pat in MOVERS:
        si = None
        for i, l in enumerate(lines):
            if l.startswith(pat):
                si = i
                break
        if si is None:
            continue
        ei = si + 1
        while ei < len(lines):
            if lines[ei].startswith('## ') or lines[ei].startswith('### '):
                break
            ei += 1
        lines = lines[:si] + lines[ei:]

    # 插到 ## 6 之后、## 7 之前
    i6 = None
    for i, l in enumerate(lines):
        if l.startswith('## 6. '):
            i6 = i
            break
    if i6 is None:
        print('FAIL: 找不到 ## 6')
        return 1
    i7 = None
    for i in range(i6 + 1, len(lines)):
        if lines[i].startswith('## 7. '):
            i7 = i
            break
    if i7 is None:
        print('FAIL: 找不到 ## 7')
        return 1

    payload = []
    for blk in extracted:
        payload.append('')
        payload.extend(blk)
    lines[i7:i7] = payload

    out = '\n'.join(lines)
    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('OK 行数 %d' % len(out.split('\n')))
    return 0


if __name__ == '__main__':
    sys.exit(main())