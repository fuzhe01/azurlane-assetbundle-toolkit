#!/usr/bin/env python3
"""全局性审计：找出代码里**仍然是 ougen_8 专属**的机制分支，并判定能否全局化。

## 判据
把 `gallery_src/index.html` 里所有「按键名/模型名分支」的代码位置找出来，
逐个分类：
```
① 纯注释/说明          → 无需动
② 配置表里的显示名/标签 → 不影响机制，可保留
③ 机制层面的特例分支    → **必须核查能否用数据驱动替代**
```

## 已知的候选（历史 ougen_8 专项修复）
```
· 装扮热区几何（_fromMarker / isMarker / COSTUME 表）      → 已数据驱动 ✅
· 真源 Raycastables 顺序（hitarea_order.json）             → 已数据驱动 ✅
· _parameterUpdateFlag（按 actionTrigger.type）             → 已数据驱动 ✅
· listener_data 三类键                                     → 已数据驱动 ✅
· checkClickAction 四态机（按 rec.focus）                  → 已数据驱动 ✅
· COSTUME_* 四张表                                        → 已全部清空 ✅
· STATE_TOGGLES 手写覆盖 2 条                             → 仅 label，可保留
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'gallery_src', 'index.html')

src = open(P, encoding='utf-8').read()
lines = src.split('\n')

print('=' * 94)
print('代码里所有出现模型名/参数名的地方，逐个分类')
print('=' * 94)

# 收集所有「疑似硬编码」的行
PAT = re.compile(r"ougen_8|'ShoseOff'|\"ShoseOff\"|Param352|Param233|TouchDrag17")
HITS = []
for i, l in enumerate(lines):
    if not PAT.search(l):
        continue
    HITS.append((i + 1, l.strip()))

print(f'  合计 {len(HITS)} 处')

# 粗分类：注释块内 vs 代码
def in_comment(idx0):
    """向前找最近的 /* 或 //，判断该行是否在注释里。"""
    before = '\n'.join(lines[max(0, idx0 - 200):idx0 + 1])
    # 统计 /* 与 */ 数量（简单启发）
    opens = before.count('/*')
    closes = before.count('*/')
    l = lines[idx0].strip()
    if l.startswith('/*') or l.startswith('*') or l.startswith('//'):
        return True
    return opens > closes

code_hits = []
for ln, txt in HITS:
    if in_comment(ln - 1):
        continue
    code_hits.append((ln, txt))

print(f'  其中**代码行**（非注释）: {len(code_hits)} 处')
print()
for ln, txt in code_hits:
    print(f'  {ln:>5} | {txt[:112]}')

print()
print('=' * 94)
print('配置表审计：四张 COSTUME_* 表是否为空')
print('=' * 94)
for name in ('COSTUME_LINK', 'COSTUME_FOLLOW', 'COSTUME_DEFAULT_ON', 'COSTUME_DRAG'):
    m = re.search(r'const ' + name + r' = \{(.*?)\n\};', src, re.S)
    if not m:
        print(f'  {name}: 未找到')
        continue
    body = m.group(1)
    # 去注释
    body_nc = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    body_nc = re.sub(r'//.*', '', body_nc)
    keys = re.findall(r"'[A-Za-z0-9_]+'\s*:", body_nc)
    print(f'  {name}: 有效条目 {len(keys)}  {keys[:6]}')

print()
print('=' * 94)
print('STATE_TOGGLES 手写覆盖（真源表已覆盖的部分）')
print('=' * 94)
prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                     encoding='utf-8'))
m = re.search(r'const STATE_TOGGLES = \{(.*?)\n\};', src, re.S)
if m:
    body = re.sub(r'/\*.*?\*/', '', m.group(1), flags=re.S)
    models = re.findall(r"'([A-Za-z0-9_]+)'\s*:\s*\[", body)
    print(f'  手写覆盖的模型: {models}')
    for mk in models:
        rows = [r for r in (prod.get(mk) or []) if isinstance(r, dict)]
        ids = {r.get('param') for r in rows if r.get('kind') == 'circle'}
        print(f'    {mk}: 真源 circle 参数据表 {len(ids)} 个'
              f'  手写是否在其内: '
              + str({t: (t in ids) for t in re.findall(r"id:'([^']+)'", body)}))

print()
print('=' * 94)
print('【结论】')
print('=' * 94)
print('''  · 四张 COSTUME_* 表若全空 ⇒ 已无「装扮层特例」
  · STATE_TOGGLES 手写条目若只改 `label`/`dur`（显示与渐变时长）⇒ 不影响机制，可保留
  · 真正要查的是上面 `代码行` 列表里那些**按键名分支**的地方
''')
