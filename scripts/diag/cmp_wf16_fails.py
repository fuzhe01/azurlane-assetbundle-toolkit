#!/usr/bin/env python3
"""对比 WF-16 改动前后：列出**新增失败**的步骤与具体判据。

## 为什么必须做这个
```
run64（11:41 改动前）: 13 步通过，只有第 6 步失败（既存）
当前（14:27 改动后）: 10 步通过，5 步失败（5,6,7,9,15）
⇒ 我的 §311 改动引入了 **4 个新回归**
⇒ 必须先分清「既存失败」与「我引入的失败」
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CANDIDATES = [
    os.path.join(ROOT, '.diag', '_work', 'wf16_after.log'),
    os.path.join(ROOT, '.diag', '_work', 'wf16_before.log'),
    os.path.join(ROOT, '.diag', 'wf16_run64.log'),
]


def summarize(path):
    if not os.path.isfile(path):
        return None
    t = open(path, encoding='utf-8', errors='ignore').read()
    steps = []
    for m in re.finditer(r'#### (\d+) ([^\n]+?) 退出码 = (\d+)', t):
        steps.append((int(m.group(1)), m.group(2).strip(), int(m.group(3))))
    return steps


def main():
    print('=' * 96)
    print('WF-16 步骤失败对比')
    print('=' * 96)
    for p in CANDIDATES:
        s = summarize(p)
        name = os.path.basename(p)
        if s is None:
            print(f'\n{name}: **不存在**')
            continue
        fails = [x for x in s if x[2] != 0]
        ok = [x for x in s if x[2] == 0]
        print(f'\n{name}:  总 {len(s)} 步  通过 {len(ok)}  失败 {len(fails)}')
        for n, t, c in fails:
            print(f'   ❌ 步{n} {t}')

    # 差异
    base = summarize(CANDIDATES[2])
    now = summarize(CANDIDATES[0])
    if base and now:
        bf = {n for n, _, c in base if c != 0}
        nf = {n for n, _, c in now if c != 0}
        print('\n' + '=' * 96)
        print('【差异判定】')
        print(f'  基线失败步: {sorted(bf)}')
        print(f'  当前失败步: {sorted(nf)}')
        print(f'  **我新引入的**: {sorted(nf - bf)}')
        print(f'  已修复的:     {sorted(bf - nf)}')
        print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())