#!/usr/bin/env python3
"""S723 归档 2.10.1（内容与 2.10.5 重叠，但含 execL 缺陷的代码位置细节）。

## 为什么归档而不是删
```
2.10.1 含 execL 缺陷的**完整代码位置**（L2894 / L8627 / L2957）与"表观绿"警示表，
这些在 2.10.5 里只有摘要 ⇒ **不能删**，逐字归档
⇒ 并在 2.10.5 加一行指向归档
```
用 archive_guard 事前拦截（防重复归档覆盖）。
"""
import hashlib
import importlib
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
guard = importlib.import_module('archive_guard')

PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH = os.path.join(ROOT, 'docs', 'archive',
                    'PROJECT_STATUS_2.10.1_change通道不生效_20261108.md')


def main():
    raw = io.open(PS, encoding='utf-8', newline='').read()
    md5_before = hashlib.md5(raw.encode('utf-8')).hexdigest()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.startswith('#### 2.10.1'):
            si = i
            break
    if si is None:
        print('FAIL: 2.10.1 未找到')
        return 1
    ei = si + 1
    while ei < len(lines):
        if re.match(r'^#{1,4} ', lines[ei]):
            break
        ei += 1
    block = lines[si:ei]
    nonempty = sum(1 for l in block if l.strip())
    print('2.10.1: L%d..L%d（%d 行，非空 %d）' % (si + 1, ei, ei - si, nonempty))

    ok, why = guard.precheck(block, ARCH)
    print('守卫: %s  %s' % ('✅ 允许' if ok else '❌ 拒绝', why))
    if not ok:
        return 1

    head = '<!-- 2.10.1 change 通道不生效（含 execL 缺陷代码位置） | 原第 %d-%d 行 | 2026-11-08 外迁 -->' % (
        si + 1, ei)
    content = head + '\n\n' + '\n'.join(block) + '\n'
    ok2, msg = guard.safe_write(ARCH, content)
    print('写盘: %s  %s' % ('✅' if ok2 else '❌', msg))
    if not ok2:
        return 1

    idx = ('#### 2.10.1 change 通道不生效（execL 缺陷代码位置 + 表观绿警示）→ 详见 '
           '[docs/archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md]'
           '(docs/archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md)')
    lines[si:ei] = [idx, '']

    out = '\n'.join(lines)
    raw2 = io.open(PS, encoding='utf-8', newline='').read()
    if hashlib.md5(raw2.encode('utf-8')).hexdigest() != md5_before:
        print('FAIL: 并发修改')
        return 2
    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    n = len(out.split('\n'))
    print('主文档行数: %d  超限=%s' % (n, n > 400))

    refs = re.findall(r'\[[^\]]+\]\(([^)]+)\)', out)
    broken = [r for r in refs if not r.startswith('http')
              and not os.path.exists(os.path.join(ROOT, r))]
    print('引用断链: %d %s' % (len(broken), broken[:3]))
    return 0


if __name__ == '__main__':
    sys.exit(main())