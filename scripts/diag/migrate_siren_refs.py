#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migrate_siren_refs.py — 把 `.diag/ref_siren/SIREN-main` 的硬编码引用改到新位置

## 做什么
扫描 `scripts/**/*.py|mjs|js`，把路径字面量改成 `third_party/siren`。
**只改路径字符串，不改逻辑**。

## 三类引用，处理方式不同
```
① models 路径   `.diag/ref_siren/SIREN-main/models`
   → third_party/siren/models（但该目录当前不存在，见下）
② src/scripts   `.diag/ref_siren/SIREN-main/src` / `scripts`
   → third_party/siren/src 等（存在）
③ .tmp/lua      `.diag/ref_siren/SIREN-main/.tmp/lua/CN`
   → third_party/siren/.tmp/lua/CN（不存在，需 pull_lua 重拉）
```

## ⚠️ models / .tmp 不随源码迁移
它们是**资产和临时产物**，不入库。迁移后这些脚本需要先补齐资产：
```
models   ← 从 Output/Live2D 或重新烘焙
.tmp/lua ← node third_party/siren/scripts/pull_lua.js --server CN
```
本脚本**只改路径**，不搬资产；搬不搬由调用方决定。

## 用法
  py -3 scripts/diag/migrate_siren_refs.py --dry-run    # 只看会改哪些
  py -3 scripts/diag/migrate_siren_refs.py --apply      # 真改
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 各种写法都要覆盖：正斜杠 / 反斜杠 / os.path.join 分段
PATTERNS = [
    # 字符串字面量：'.diag/ref_siren/SIREN-main' 或 r'.diag\ref_siren\SIREN-main'
    (re.compile(r"""(['"])\.diag[/\\]ref_siren[/\\]SIREN-main\1"""), None),
    # os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', ...)
    (re.compile(r"""['"]\.diag['"]\s*,\s*['"]ref_siren['"]\s*,\s*['"]SIREN-main['"]"""), None),
    # 路径里带前缀的（如 ROOT + r'\.diag\ref_siren\SIREN-main\src\...'）
    (re.compile(r"""\.diag[/\\]ref_siren[/\\]SIREN-main"""), None),
]

NEW_SLASH = 'third_party/siren'
NEW_JOIN = "'third_party', 'siren'"


def scan():
    hits = []
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, 'scripts')):
        dirnames[:] = [d for d in dirnames if d not in ('__pycache__', 'node_modules')]
        for fn in filenames:
            if not fn.endswith(('.py', '.mjs', '.js')):
                continue
            p = os.path.join(dirpath, fn)
            try:
                s = io.open(p, encoding='utf-8').read()
            except Exception:
                continue
            if 'ref_siren' not in s:
                continue
            # 排除：① 本脚本自己（注释里写着旧路径）② siren_paths.py（SIREN_LEGACY 常量要保留旧值）
            if fn in ('migrate_siren_refs.py', 'siren_paths.py'):
                continue
            n = s.count('ref_siren')
            hits.append((p, n, s))
    return hits


def patch(s):
    out = s
    # ① os.path.join 分段写法
    out = re.sub(r"""['"]\.diag['"]\s*,\s*['"]ref_siren['"]\s*,\s*['"]SIREN-main['"]""",
                 NEW_JOIN, out)
    # ② 引号包裹的完整路径
    out = re.sub(r"""(['"])\.diag[/\\]ref_siren[/\\]SIREN-main\1""",
                 lambda m: m.group(1) + NEW_SLASH + m.group(1), out)
    # ③ 裸路径（在 r'' 里、注释里、或 ROOT + 拼接）
    out = re.sub(r"""\.diag[/\\]ref_siren[/\\]SIREN-main""", NEW_SLASH, out)
    return out


def main():
    apply = '--apply' in sys.argv
    hits = scan()
    print('含 ref_siren 的文件: %d 个\n' % len(hits))
    total = 0
    changed = 0
    for p, n, s in hits:
        new = patch(s)
        rel = p.replace(ROOT + os.sep, '')
        if new != s:
            changed += 1
            total += n
            print('  %-52s %d 处' % (rel, n))
            if apply:
                io.open(p, 'w', encoding='utf-8', newline='').write(new)
        else:
            print('  %-52s %d 处（模式未匹配，需手工看）' % (rel, n))
    print()
    print('合计 %d 个文件 / %d 处引用' % (changed, total))
    if not apply:
        print('\n（--dry-run：未写盘。加 --apply 真改）')
    else:
        print('\n已写盘。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
