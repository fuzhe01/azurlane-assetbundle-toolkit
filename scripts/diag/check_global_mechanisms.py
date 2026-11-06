#!/usr/bin/env python3
"""全局性护栏：检查代码里是否存在「只对某模型生效」的机制分支。

## 用户要求
「此前以及以后所有对 ougen_8 模型的修改都应该提高到全局，
 让被解决的问题不在其它地方复现。」

## 本脚本判定规则（三档）
```
① 配置表的**显示层**字段（label / dur / 中文名）   ⇒ 允许按模型写（不影响机制）
② 配置表的**机制层**字段（参数值 / 联动 / 默认档） ⇒ **禁止**（必须数据驱动）
③ 代码里的模型名分支（if 判断）                   ⇒ **禁止**
```

## 退出码
0 = 干净；1 = 发现问题（列出具体行号）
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

FAIL = []


def strip_comments(text):
    """去掉 /* */ 与 // 注释，保留字符串字面量。"""
    out = []
    i = 0
    n = len(text)
    in_str = None
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == in_str:
                in_str = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            in_str = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                break
            # 保留换行，行号不变
            out.append('\n' * text.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(src)
code_lines = code.split('\n')

print('=' * 94)
print('护栏 ①：代码里是否按**模型名**分支（排除注释与字符串常量）')
print('=' * 94)

MODEL_RE = re.compile(r"sk\.key\s*===\s*['\"]|===\s*['\"]ougen_8['\"]|"
                      r"\[\s*['\"]ougen_8['\"]\s*\]")
hits = []
for i, l in enumerate(code_lines):
    if MODEL_RE.search(l):
        hits.append((i + 1, l.strip()))
if hits:
    for ln, txt in hits:
        print(f'  ✗ {ln:>5} | {txt[:112]}')
        FAIL.append(f'代码按模型名分支 @{ln}')
else:
    print('  ✅ 无（所有机制分支都按数据/字段判定，不认模型名）')

print()
print('=' * 94)
print('护栏 ②：四张机制表是否为空（机制层不允许硬编码条目）')
print('=' * 94)
TABLES = ('COSTUME_LINK', 'COSTUME_FOLLOW', 'COSTUME_DEFAULT_ON', 'COSTUME_DRAG')
for name in TABLES:
    # 🔴 2026-11-06 修假红：**在原始源码里定位块，再对局部剥注释**
    #    ## 事故
    #    ```
    #    原实现用文件级 `code`（全文件 strip_comments 的结果）去匹配
    #    而 `strip_comments` 是状态机，遇到模板字符串 / 正则字面量 / 中文引号会错乱，
    #    一旦错进 in_str 就一直出不来 ⇒ **后面的 /* */ 全部没被剥**
    #    实测：剥后 COSTUME_DRAG 块里仍留着注释中的 'ougen_8': ⇒ 报「非空」假红
    #    ```
    #    ## 修法
    #    ```
    #    ① 先在**原始 src**里定位 `const NAME = {` … `\n};`（不依赖剥注释）
    #    ② 只对这个块调 strip_comments（局部状态机，不会被前面的引号带偏）
    #    ③ 再提取键
    #    ```
    #    ⚠️ 判据：`COSTUME_DRAG` 实际是空的（注释写着「已清空（2026-11-02）」），
    #       本条修好后它必须变成 ✅ 空；若仍报非空 ⇒ 说明真有条目，那才是真缺口。
    m = re.search(r'const ' + name + r' = \{(.*?)\n\};', src, re.S)
    if not m:
        print(f'  ⚠️ {name}: 未找到')
        continue
    body_local = strip_comments(m.group(1))   # ← 只剥这一块
    keys = re.findall(r"'([A-Za-z0-9_]+)'\s*:", body_local)
    # `dir:'x'` 之类的字段值也会被匹配，过滤掉
    keys = [k for k in keys if not k.islower() or len(k) > 3]
    if keys:
        print(f'  ✗ {name}: 非空 {keys[:6]}')
        FAIL.append(f'{name} 非空')
    else:
        print(f'  ✅ {name}: 空')

print()
print('=' * 94)
print('护栏 ③：STATE_TOGGLES 手写条目是否只改显示层字段')
print('=' * 94)
m = re.search(r'const STATE_TOGGLES = \{(.*?)\n\};', code, re.S)
if m:
    body = m.group(1)
    # 找出所有条目对象
    ENT = re.findall(r'\{([^{}]*trigger[^{}]*)\}', body)
    MECH_FIELDS = ('id', 'target', 'lo', 'hi', 'def', 'mode', 'kind')
    SHOW_FIELDS = ('label', 'dur', 'trigger')
    ok = True
    for ent in ENT:
        fields = re.findall(r'([A-Za-z_][A-Za-z0-9_]*)\s*:', ent)
        mech = [f for f in fields if f in MECH_FIELDS and f != 'id']
        # `id` 是参数名（真源值），允许
        if mech:
            print(f'  ⚠️ 条目含机制层字段 {mech}: {ent.strip()[:80]}')
            ok = False
    if ok:
        print('  ✅ 手写条目只改 label / dur（显示与渐变时长），机制值全部来自真源表')
else:
    print('  ⚠️ STATE_TOGGLES 未找到')

print()
print('=' * 94)
print('护栏 ④：机制读取是否**无条件**（不依赖模型名）')
print('=' * 94)
# 每个关键机制都应该在读「当前模型的表」，而不是 if(model==X)
MECH_READS = {
    '_truthStateFor': '_truthStateFor',
    '_zoneStateFor': '_zoneStateFor',
    'hitarea_order / RAYCAST_ORDER': 'RAYCAST_ORDER',
    'param_drawables / PARAM_DRAWABLES': 'PARAM_DRAWABLES',
    'costume / COSTUME': 'COSTUME',
}
for label, ident in MECH_READS.items():
    # 检查这些标识符的**使用点**里有没有跟模型名比较
    cnt = code.count(ident)
    bad = [i + 1 for i, l in enumerate(code_lines)
           if ident in l and re.search(r"ougen_8|sk\.key\s*===", l)]
    if bad:
        print(f'  ✗ {label}: 在 {bad} 行与模型名混用')
        FAIL.append(f'{label} 与模型名混用')
    else:
        print(f'  ✅ {label}: 出现 {cnt} 次，全部无条件读取')

print()
print('=' * 94)
print('【结论】')
print('=' * 94)
if FAIL:
    print(f'  ✗ {len(FAIL)} 项未通过：')
    for f in FAIL:
        print(f'    · {f}')
    sys.exit(1)
print('  ✅ 全部通过 —— 代码里没有任何「只对某模型生效」的机制分支')
print('     ⇒ 任何机制的失效都只会是「真源没有该数据」，不会是「我们没接」')
sys.exit(0)
