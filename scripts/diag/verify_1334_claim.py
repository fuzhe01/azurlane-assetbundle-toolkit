"""独立核实审核员指出的 SLIDEWAY_WIDTH = 1334。

## 审核员说
```
我声称：「47276 个 lua，1334 有 112 处命中，全是 buff id / icon id，
         没有一处是 UI 设计宽度」
审核员说这是**可证伪的假陈述**：
  精确词边界匹配只有 17 文件 / 81 行
  其中 view\\activity\\valentineqtegame\\valentineqtegameconst.lua:8
    slot0.SLIDEWAY_WIDTH = 1334
  是滑条宽度（UI 布局尺寸）
```

## 本脚本要回答
```
① 我的「112」是怎么来的？（宽匹配 vs 词边界）
② 有没有 WIDTH/size 相关的 1334？
③ 如果有，那条是不是 UI 布局尺寸？
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\AzurLaneLuaScripts\CN'

methods = {
    'raw 子串 "1334"': re.compile(r'1334'),
    '词边界 (?<![0-9A-Za-z_.])1334(?![0-9A-Za-z_])':
        re.compile(r'(?<![0-9A-Za-z_.])1334(?![0-9A-Za-z_])'),
    '精确赋值 = 1334 结尾':
        re.compile(r'=\s*1334\s*[,;)\n]'),
}

results = {}
for label, pat in methods.items():
    rows = []
    nfiles = 0
    scanned = 0
    for dp, _, fns in os.walk(ROOT):
        for fn in fns:
            if not fn.endswith('.lua'):
                continue
            p = os.path.join(dp, fn)
            scanned += 1
            try:
                txt = io.open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            if '1334' not in txt:
                continue
            hit_here = False
            for i, l in enumerate(txt.split('\n'), 1):
                if pat.search(l):
                    rows.append((os.path.relpath(p, ROOT), i, l.strip()[:80]))
                    hit_here = True
            if hit_here:
                nfiles += 1
    results[label] = (nfiles, len(rows), rows)

print('=== 三种匹配口径对比（扫描 %d 个 lua）===' % scanned)
for label, (nf, nr, _) in results.items():
    print('  %-46s 文件 %-4d 行 %-5d' % (label, nf, nr))

print()
print('=== 关键：找出所有含 WIDTH / size / Size 的 1334 行 ===')
kw = re.compile(r'WIDTH|Width|width|size|Size|SIZE')
for label, (nf, nr, rows) in results.items():
    hits = [(f, i, t) for f, i, t in rows if kw.search(t)]
    print()
    print('--- 口径: %s ---' % label)
    print('  含 UI 尺寸关键词的行: %d' % len(hits))
    for f, i, t in hits[:10]:
        print('    %s:%d  %s' % (f, i, t))

print()
print('=== 审核员点名的文件是否存在 ===')
target = os.path.join(ROOT, r'view\activity\valentineqtegame\valentineqtegameconst.lua')
print('  路径:', target)
print('  存在:', os.path.isfile(target))
if os.path.isfile(target):
    lines = io.open(target, encoding='utf-8', errors='replace').read().split('\n')
    for i, l in enumerate(lines, 1):
        if '1334' in l or 'SLIDEWAY' in l:
            print('    L%-5d %s' % (i, l.strip()[:80]))