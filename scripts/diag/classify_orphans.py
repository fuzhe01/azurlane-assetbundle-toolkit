"""精确分类 28 个孤儿生成器：哪些是真需要入管线，哪些是一次性诊断。

## 为什么要分类
```
verify_pipeline_sync 把「所有不在 STEPS 里、但能写产物的脚本」都记为孤儿
⇒ 28 个里大部分是一次性诊断/取证脚本（a1_* / c4_* / audit_*）
⇒ 它们本来就不该进管线，记为孤儿是**误报**
⇒ 真正该关注的只有「日常重建会用到、且能改写正式产物」的那几个
```

## 分类判据
```
A. 真需要入管线：能写 Output/gallery_v2 下的正式产物 + 名字像 build_*/extract_*
B. 一次性诊断：名字含 audit_/probe_/a1_/c4_/analyze_/verify_/check_
C. 手工工具：名字含 merge_/patch_/fix_/backfill_（人工介入用，不该自动跑）
```
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 从 verify_pipeline_sync 的输出里取孤儿清单
r = subprocess.run(['py', '-3', 'scripts/verify_pipeline_sync.py'],
                   capture_output=True, text=True, encoding='utf-8',
                   errors='replace', cwd=ROOT)
out = (r.stdout or '') + (r.stderr or '')

# 找孤儿段
orphans = set()
for m in re.finditer(r'孤儿写入者（不在管道）: (.+)', out):
    for n in m.group(1).split(','):
        n = n.strip()
        if n.endswith('.py'):
            orphans.add(n)

# 也从「其余」列表找
for m in re.finditer(r'^\s{5}(\w+\.py)\s+\d+ 行', out, re.M):
    pass  # .diag 依赖，不是生成器

print('=== 孤儿清单（%d 个）===' % len(orphans))
for n in sorted(orphans):
    print('  ', n)

# 分类
PAT_BUILD = re.compile(r'(build|extract|gen|make)_', re.I)
PAT_DIAG = re.compile(r'(audit|probe|verify|check|analyze|a1_|c4_|diag_|survey)', re.I)
PAT_MANUAL = re.compile(r'(merge|patch|fix|backfill|repair|reaudit)', re.I)

A, B, C, D = [], [], [], []
for n in sorted(orphans):
    if PAT_DIAG.search(n) and not PAT_BUILD.search(n):
        B.append(n)
    elif PAT_MANUAL.search(n):
        C.append(n)
    elif PAT_BUILD.search(n):
        # 再判是否真写正式产物
        p = os.path.join(ROOT, 'scripts', n)
        writes_out = False
        if os.path.isfile(p):
            try:
                txt = io.open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                txt = ''
            writes_out = bool(re.search(r"GALLERY_OUT|gallery_v2", txt)) and \
                         bool(re.search(r"json\.dump|write\(", txt))
        if writes_out:
            A.append(n)
        else:
            D.append(n)
    else:
        D.append(n)

print()
print('=== A. 真需要入管线（写正式产物 + build/extract 名）===')
for n in A:
    print('  🔴', n)
print('  共 %d 个' % len(A))

print()
print('=== B. 一次性诊断（不该进管线）===')
for n in B:
    print('  ', n)
print('  共 %d 个' % len(B))

print()
print('=== C. 手工工具（人工介入用，不该自动跑）===')
for n in C:
    print('  ', n)
print('  共 %d 个' % len(C))

print()
print('=== D. 其它（需逐个看）===')
for n in D:
    print('  ', n)
print('  共 %d 个' % len(D))