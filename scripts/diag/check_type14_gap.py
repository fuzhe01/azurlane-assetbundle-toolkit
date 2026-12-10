"""核实 type14 (DRAG_MOVE_DOWN_UP) 的实现状态与数据。

## 要回答三件事
```
① 全库有多少 type14 行？（数据侧）
② 页面里有没有 t===14 / type===14 的处理分支？（实现侧）
③ 若有，是否真的做了"按住累积推进"？（语义侧）
```
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = ROOT + r'\Output\gallery_v2\ship_l2d_map.json'
IDX = ROOT + r'\gallery_src\index.html'

# ① 数据侧
d = json.load(io.open(MAP, encoding='utf-8'))
n14 = 0
models14 = set()
samples = []
for k, rows in d.items():
    if not isinstance(rows, list):
        continue
    for r in rows:
        at = r.get('at') or {}
        if str(at.get('type')) == '14':
            n14 += 1
            models14.add(k)
            if len(samples) < 6:
                samples.append({
                    'model': k, 'draw': r.get('draw'),
                    'action': r.get('action'),
                    'parameter': at.get('parameter'),
                    'num': at.get('num'),
                    'rate': at.get('rate'),
                })
print('=== ① 数据侧：type14 行 ===')
print('  总行数: %d' % n14)
print('  模型数: %d' % len(models14))
for s in samples:
    print('   ', json.dumps(s, ensure_ascii=False))

# ② 实现侧
src = io.open(IDX, encoding='utf-8', errors='replace').read()
lines = src.split('\n')
print()
print('=== ② 实现侧：type14 分支 ===')
pats = [r't\s*===\s*14', r'type\s*===\s*14', r'Number\([^)]*type[^)]*\)\s*===\s*14',
        r'DRAG_MOVE_DOWN_UP', r'moveCheckStep', r'parameterMove\b']
# 🔴 2026-12-10 审核修：原实现只判行首（startswith // * /*），
#    不跟踪块注释状态 ⇒ 块注释内以正文开头的行被误判为活代码
#    （实测 L17724 在 /* L17706 ... */ L17726 块注释内，被误报成「非注释 1 处」）


def comment_mask(ls):
    """返回 bool 列表：True = 该行处于块注释内或整行注释。"""
    mask = [False] * len(ls)
    in_block = False
    for i, l in enumerate(ls):
        t = l.strip()
        if in_block:
            mask[i] = True
            if '*/' in t:
                in_block = False
            continue
        if t.startswith('//'):
            mask[i] = True
            continue
        if '/*' in t:
            mask[i] = True
            after = t.split('/*', 1)[1]
            if '*/' not in after:
                in_block = True
            continue
    return mask


MASK = comment_mask(lines)
for p in pats:
    hits = [(i + 1, lines[i].strip()) for i in range(len(lines))
            if re.search(p, lines[i])]
    real = [(n, t) for n, t in hits if not MASK[n - 1]]
    print('  %-40s 总 %d 处，非注释 %d 处' % (p, len(hits), len(real)))
    for n, t in real[:4]:
        print('      L%-6d %s' % (n, t[:80]))

# ③ 语义侧：type13 与 type14 的分支对比
print()
print('=== ③ 语义侧：t===13 分支实际做了什么 ===')
for i, l in enumerate(lines):
    if re.search(r'if\(t===13\)', l):
        print('  找到 if(t===13) 在 L%d' % (i + 1))
        for j in range(i, min(i + 30, len(lines))):
            t = lines[j]
            if 'parameterMoveTrigger' in t or 'num' in t or '0.1' in t:
                print('      %5d| %s' % (j + 1, t.strip()[:80]))
        break

print()
print('=== 结论 ===')
# 🔴 2026-12-10 审核修：原来 n14==0 时**跳过全部实现侧输出**，
#    等于「数据没有就不检查代码」，这正好掩盖了 type14 分支是否存在
if n14 == 0:
    print('  数据侧：全库无 type14 ⇒ 无样本')
else:
    print('  数据侧：有 %d 行 type14（%d 个模型）' % (n14, len(models14)))

# 实现侧**无条件**检查（不看数据多少）
has14 = any(re.search(r't\s*===\s*14|type\s*===\s*14', lines[i])
            and not MASK[i] for i in range(len(lines)))
hasMCS = any('moveCheckStep' in lines[i] and not MASK[i]
             for i in range(len(lines)))
hasPM = any(re.search(r'\bparameterMove\b', lines[i]) and not MASK[i]
            for i in range(len(lines)))
print('  实现侧：type14 分支      %s' % ('存在' if has14 else '**不存在**'))
print('  实现侧：moveCheckStep    %s（属 type13，见 D24_CORRECTION）'
      % ('存在' if hasMCS else '**不存在**'))
print('  实现侧：parameterMove    %s' % ('存在' if hasPM else '**不存在**'))
if n14 == 0 and not has14:
    print('  ⇒ 数据 0 行 + 无实现 = 自洽（开发决定不实现，代码注释也写了「行数 0」）')
elif n14 > 0 and not has14:
    print('  ⇒ 真实缺口：有数据、无实现')