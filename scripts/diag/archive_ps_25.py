#!/usr/bin/env python3
"""S623 PROJECT_STATUS 412 行 > 400 红线 ⇒ 按 AGENTS.md 归档。

## 要求（AGENTS.md 体量红线）
```
超过约 400 行即触发归档：当次会话内把溢出内容移入 docs/archive/
归档 = 逐字外迁，不是删除。迁出的每一行都要原样出现在 docs/archive/ 里
（带 `<!-- 标题 | 原第 a-b 行 -->` 溯源注释），并做四条核对：
  ① 原文非空行逐行能在「新主文档+归档」里查到
  ② 归档块与 git show HEAD: 的对应行区间整块比对逐字相同
  ③ 主文档文件引用断链为 0
  ④ 写盘前重取原文 md5 与读入时一致
```

## 本脚本：外迁 2.5 章（99 行，历史细节最多）
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH_DIR = os.path.join(ROOT, 'docs', 'archive')
ARCH = os.path.join(ARCH_DIR, 'PROJECT_STATUS_2.5_Live2D还原_20261108.md')


def main():
    raw = io.open(PS, encoding='utf-8', newline='').read()
    md5_before = hashlib.md5(raw.encode('utf-8')).hexdigest()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')
    print('起始行数: %d  md5=%s' % (len(lines), md5_before[:16]))

    # 找 2.5 章范围
    si = None
    for i, l in enumerate(lines):
        if l.startswith('### 2.5 '):
            si = i
            break
    if si is None:
        print('FAIL: 2.5 章未找到')
        return 1
    ei = si + 1
    while ei < len(lines):
        if lines[ei].startswith('### 2.6 ') or lines[ei].startswith('## '):
            break
        ei += 1
    print('2.5 章: L%d..L%d（%d 行）' % (si + 1, ei, ei - si))

    block = lines[si:ei]
    nonempty = [l for l in block if l.strip()]
    print('非空行: %d' % len(nonempty))

    os.makedirs(ARCH_DIR, exist_ok=True)

    # 写归档文件
    head_nl = '<!-- 2.5 Live2D 模型还原 | 原第 %d-%d 行 | 2026-11-08 外迁 -->' % (
        si + 1, ei)
    content = head_nl + '\n\n' + '\n'.join(block) + '\n'
    io.open(ARCH, 'w', encoding='utf-8', newline='\n').write(content)

    # 主文档替换为一条索引
    idx_line = ('### 2.5 Live2D 模型还原 ✅（详细历史见 '
                '[docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md]'
                '(archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md)）')
    lines[si:ei] = [idx_line, '']

    out = '\n'.join(lines)
    # ④ 写盘前重取 md5 与读入时一致
    raw2 = io.open(PS, encoding='utf-8', newline='').read()
    if hashlib.md5(raw2.encode('utf-8')).hexdigest() != md5_before:
        print('FAIL: 原文已被并发修改（md5 不符）')
        return 2
    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('主文档新行数: %d' % len(out.split('\n')))

    # ① 逐行核对
    newps = io.open(PS, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    arch = io.open(ARCH, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    combined = newps + '\n' + arch
    miss = [l for l in nonempty if l not in combined]
    print('① 逐行核对: 缺失 %d 行' % len(miss))
    if miss:
        for m in miss[:5]:
            print('   缺: %s' % m[:80])

    # ③ 文件引用断链
    import re
    refs = re.findall(r'\[[^\]]+\]\(([^)]+)\)', newps)
    broken = []
    for r in refs:
        if r.startswith('http'):
            continue
        cand = os.path.join(os.path.dirname(PS), r)
        if not os.path.isfile(cand) and not os.path.isdir(cand):
            broken.append(r)
    print('③ 引用断链: %d 处 %s' % (len(broken), broken[:4]))
    return 0


if __name__ == '__main__':
    sys.exit(main())