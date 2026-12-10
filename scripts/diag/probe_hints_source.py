"""查 SIREN 的 hintsCtl.update() 返回结构（zones/carried/rings/dots 的数据源）。

## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

p = ROOT + r'\.diag\ref_siren\SIREN-main\src\components\stage\stageLifecycle.js'
s = io.open(p, encoding='utf-8', errors='replace').read()
lines = s.split('\n')

print('=== ① hintsCtl 相关行 ===')
for i, l in enumerate(lines, 1):
    if 'hintsCtl' in l or 'hints' in l.lower():
        print('  L%-5d %s' % (i, l.strip()[:92]))

print()
print('=== ② 找 hints 模块 ===')
import os
import glob
# 🔴 2026-12-10 审核修（P1-6）：glob('**/*hint*') 只中目录，不中其中文件
#   改为 glob('**/*.js') 后按路径含 hint 过滤
for f in glob.glob(os.path.join(ROOT, '.diag/ref_siren/SIREN-main/src/**/*.js'),
                   recursive=True):
    if os.path.isfile(f) and 'hint' in f.lower():
        print('  ', f.replace(ROOT + '\\', ''))

print()
print('=== ③ 若找到 hint 模块，看它的 update 返回 ===')
cands = []
for pat in ['**/*hint*', '**/*Hint*']:
    cands += glob.glob(os.path.join(ROOT, '.diag/ref_siren/SIREN-main/src', pat),
                       recursive=True)
seen = set()
for f in cands:
    if not f.endswith('.js') or f in seen:
        continue
    seen.add(f)
    txt = io.open(f, encoding='utf-8', errors='replace').read()
    if 'state' not in txt or 'return' not in txt:
        continue
    print()
    print('--- %s ---' % f.replace(ROOT + '\\', ''))
    ls = txt.split('\n')
    for i, l in enumerate(ls, 1):
        if re.search(r'return\s*\{', l):
            depth = 0
            for j in range(i - 1, min(i + 28, len(ls))):
                cur = ls[j]
                depth += cur.count('{') - cur.count('}')
                print('  %4d| %s' % (j + 1, cur[:88]))
                if depth <= 0 and j > i - 1:
                    break
            break