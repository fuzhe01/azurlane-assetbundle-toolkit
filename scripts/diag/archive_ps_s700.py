#!/usr/bin/env python3
"""S700 用 archive_guard 安全归档 2.10.2 + 2.10.3（防覆盖 + 事后校验）。"""
import hashlib
import importlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
guard = importlib.import_module('archive_guard')

PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH_DIR = os.path.join(ROOT, 'docs', 'archive')

TARGETS = [
    ('#### 2.10.2', '判定区点击行为已与真源对齐',
     'PROJECT_STATUS_2.10.2_判定区对齐_20261108.md'),
    ('#### 2.10.3', '判定区多模型验证',
     'PROJECT_STATUS_2.10.3_多模型验证_20261108.md'),
]


def main():
    raw = io.open(PS, encoding='utf-8', newline='').read()
    md5_before = hashlib.md5(raw.encode('utf-8')).hexdigest()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')
    print('起始行数: %d' % len(lines))

    os.makedirs(ARCH_DIR, exist_ok=True)

    # 从后往前处理（避免行号偏移）
    plans = []
    for anchor, title, fname in TARGETS:
        si = None
        for i, l in enumerate(lines):
            if l.startswith(anchor):
                si = i
                break
        if si is None:
            print('  ⚠️ %s 未找到，跳过' % anchor)
            continue
        ei = si + 1
        while ei < len(lines):
            if re.match(r'^#{1,4} ', lines[ei]):
                break
            ei += 1
        plans.append((si, ei, anchor, title, fname))
    plans.sort(key=lambda x: -x[0])

    for si, ei, anchor, title, fname in plans:
        block = lines[si:ei]
        target = os.path.join(ARCH_DIR, fname)
        nonempty = sum(1 for l in block if l.strip())
        print('')
        print('  归档 %s: L%d..L%d（%d 行，非空 %d）'
              % (anchor, si + 1, ei, ei - si, nonempty))
        ok, why = guard.precheck(block, target)
        print('    守卫: %s  %s' % ('✅ 允许' if ok else '❌ 拒绝', why))
        if not ok:
            continue
        head = '<!-- %s | 原第 %d-%d 行 | 2026-11-08 外迁 -->' % (
            title, si + 1, ei)
        content = head + '\n\n' + '\n'.join(block) + '\n'
        ok2, msg = guard.safe_write(target, content)
        print('    写盘: %s  %s' % ('✅' if ok2 else '❌', msg))
        if ok2:
            idx = '%s … → [docs/archive/%s](docs/archive/%s)' % (
                anchor, fname, fname)
            lines[si:ei] = [idx, '']

    out = '\n'.join(lines)
    raw2 = io.open(PS, encoding='utf-8', newline='').read()
    if hashlib.md5(raw2.encode('utf-8')).hexdigest() != md5_before:
        print('FAIL: 并发修改')
        return 2
    io.open(PS, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    n = len(out.split('\n'))
    print('')
    print('主文档新行数: %d  超限=%s' % (n, n > 400))

    refs = re.findall(r'\[[^\]]+\]\(([^)]+)\)', out)
    broken = [r for r in refs if not r.startswith('http')
              and not os.path.exists(os.path.join(ROOT, r))]
    print('引用断链: %d %s' % (len(broken), broken[:3]))
    return 0


if __name__ == '__main__':
    import re
    sys.exit(main())