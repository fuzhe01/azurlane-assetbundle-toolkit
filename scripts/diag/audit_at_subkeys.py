"""严格版：先看导出时哪些 at.X 被展平成 rec.X，再查 rec.X/am.X 有没有消费。

## 为什么上一版是错的（自己抓到的假阳性）
`at.target` 在导出时被展平：
```js
target:(typeof r.target==='number')?r.target
      :((r.at&&typeof r.at.target==='number')?r.at.target:null),
```
⇒ 消费侧读 `am.target` / `rec.target`，不会出现字面 `at.target`。
我上一版只搜 `at.X` 写法 ⇒ 把已消费的判成"无" ⇒ 假阳性。

## 本版判据（三步）
① 从**导出代码**里抓「at.X → rec.Y」的展平映射（正则解析真实代码）
② 对每个 at 子键，检查三条消费路径任一成立：
   · `at.<k>` / `am.at.<k>` / `rec.at.<k>` / `.at[<k>]`
   · 展平后的 `am.<Y>` / `rec.<Y>` 参与分支
   · 被整体传递（`JSON.stringify(am)` 不可算 —— 必须有分支）
③ 只有三条都不成立才算"无消费"
"""
import io
import json
import os
import re
from collections import Counter

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')

src = io.open(IDX, encoding='utf-8').read()
code = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
code = re.sub(r'^\s*//.*$', '', code, flags=re.M)

data = json.load(open(MAP, encoding='utf-8'))

sub = Counter()
models = {}
for m, rows in data.items():
    for r in rows or []:
        at = r.get('at')
        if not isinstance(at, dict):
            continue
        for k in at:
            sub[k] += 1
            models.setdefault(k, set()).add(m)

# ① 抓展平映射：`Y:(...)?r.Y:((r.at&&typeof r.at.X...)` 这种写法
flat = {}
for mm in re.finditer(
        r'(\w+)\s*:\s*[^,\n]{0,60}r\.at\s*&&\s*typeof\s+r\.at\.(\w+)', code):
    flat[mm.group(2)] = mm.group(1)
# 也抓 `r.at.X` 直接赋给同名字段的
for mm in re.finditer(r'(\w+)\s*:\s*r\.at\.(\w+)', code):
    flat.setdefault(mm.group(2), mm.group(1))

print('=== 导出时的展平映射（at.X → rec.Y）===')
for k, v in sorted(flat.items()):
    print('  at.%-16s → rec.%s' % (k, v))
print()


def branch_used(field):
    """该字段是否参与分支/比较（不是单纯赋值）。"""
    f = re.escape(field)
    pats = [
        r'\b%s\b\s*(===|!==|==|!=|<|>|\?|&&|\|\|)' % f,
        r'(===|!==|==|!=|<|>|\?|&&|\|\|)\s*[^\n]{0,40}\b%s\b' % f,
        r'\bif\s*\([^\n]{0,60}\b%s\b' % f,
        r'\.filter\([^\n]{0,60}\b%s\b' % f,
        r'\b%s\s*\.\s*\w+\(' % f,          # x.field(...) 方法调用
        r'\b%s\s*\[' % f,                   # x.field[...]
    ]
    for p in pats:
        mm = re.search(p, code)
        if mm:
            return code.count('\n', 0, mm.start()) + 1
    return None


print('=' * 76)
print('逐个 at 子键判定（含展平路径）')
print('=' * 76)
print('  %-18s %6s %5s  %-22s %s' % ('at 子键', '条目', '模型', '消费路径', '位置'))
missing = []
for k, n in sorted(sub.items(), key=lambda x: -x[1]):
    paths = []
    line = None
    # 路径 A：字面 at.X
    for p in (r'\bat\.%s\b' % re.escape(k), r'\bam\.at\.%s\b' % re.escape(k),
              r'\brec\.at\.%s\b' % re.escape(k),
              r'\.at\[\s*[\'\"]%s[\'\"]\s*\]' % re.escape(k)):
        mm = re.search(p, code)
        if mm:
            line = code.count('\n', 0, mm.start()) + 1
            paths.append('at.%s@L%d' % (k, line))
            break
    # 路径 B：展平后字段参与分支
    if k in flat:
        ln2 = branch_used(flat[k])
        if ln2:
            paths.append('%s@L%d' % (flat[k], ln2))
            if not line:
                line = ln2
    # 路径 C：字段名本身（如 num/action 常被展平到 rec 同名）
    if not paths:
        ln3 = branch_used(k)
        if ln3:
            paths.append('%s@L%d' % (k, ln3))
            line = ln3
    mark = ' / '.join(paths) if paths else '❌ 无'
    print('  %-18s %6d %5d  %-22s %s' % (k, n, len(models.get(k, ())), mark,
                                          line or ''))
    if not paths:
        missing.append((k, n, len(models.get(k, ()))))

print()
print('=' * 76)
print('  at 子键 %d 个，有消费 %d，无消费 %d'
      % (len(sub), len(sub) - len(missing), len(missing)))
print('=' * 76)
if missing:
    print('  ❌ 确认无消费（三条路径都不成立）：')
    for k, n, nm in sorted(missing, key=lambda x: -x[1]):
        print('     at.%-16s %5d 条 / %3d 模型' % (k, n, nm))
