#!/usr/bin/env python3
"""宏观体检：找出「应该全局修、我却一个个修」的结构性问题。

## 用户的问题
> 「除了结构性鸿沟，还有什么宏观上的问题吗？
>   像『idle 一只鞋』这种单独的问题应该通过全局修改就能解决，而不是一个个单独修」

## 本脚本体检 6 个维度
```
① 写者数量：有多少条独立的「写参数」通道（越多越容易互相打架）
② 绕过者：有多少处**直接写 core**（绕过 paramExec 的优先级裁决）
③ 硬编码：模型名 / 参数名 在代码里出现多少次（单点特判风险）
④ 特判分支：`if(sk.key===...)` / `if(模型名)` 这类按模型分支
⑤ 分散的「跳过表」：黑名单/白名单有几份（每份都可能漏）
⑥ 判据副本：同一个语义有几个实现（如「是否 idle」有几处判定）
```
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


raw = open(P, encoding='utf-8').read()
code = strip_comments(raw)
CL = code.split('\n')

print('=' * 96)
print('宏观体检：哪些问题本该全局修')
print('=' * 96)

# ① 写者
puts = [i + 1 for i, l in enumerate(CL) if 'paramExec.put(' in l]
print(f'\n【① 写参数的通道】`paramExec.put` 调用点 **{len(puts)}** 个')

# ② 绕过者
print(f'\n【② 绕过 paramExec 直接写 core 的】')
for name in ('setParameterValueById', 'setParameterValueByIndex',
             'saveParameters', 'loadParameters', 'update'):
    hits = [i + 1 for i, l in enumerate(CL) if re.search(r'\.' + name + r'\s*\(', l)]
    print(f'  {name:<26} {len(hits):>3} 处')
    if name in ('setParameterValueById', 'setParameterValueByIndex') and len(hits) > 3:
        for h in hits[:12]:
            print(f'      {h}: {CL[h-1].strip()[:88]}')

# ③ 硬编码
print(f'\n【③ 硬编码的模型名 / 参数名（单点特判风险）】')
names = ['ougen_8', 'ButtHeart1', 'KissShow', 'ShoseOff', 'TouchDrag17',
         'Param352', 'Param500', 'Param494', 'Stock1', 'Stock2']
for nm in names:
    c = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(nm) + r'(?![A-Za-z0-9_])', code))
    if c:
        print(f'  {nm:<14} {c:>3} 处')

# ④ 按模型分支
print(f'\n【④ 按模型分支的写法】')
hits = [i + 1 for i, l in enumerate(CL)
        if re.search(r"sk\.key\s*[=!]=\s*['\"]", l) or re.search(r"['\"]\w+['\"]\s*===\s*sk\.key", l)]
print(f'  共 {len(hits)} 处')
for h in hits[:15]:
    print(f'    {h}: {CL[h-1].strip()[:90]}')

# ⑤ 跳过表
print(f'\n【⑤ 分散的跳过表 / 黑名单 / 白名单】')
for pat, desc in ((r'_skip', '通用 skip'),
                  (r'_REL_SKIP', '构图参数黑名单'),
                  (r'_wdvSkipIdx', '写默认值跳过集'),
                  (r'ConstSkip|CONST_SKIP', '定值曲线跳过'),
                  (r'ignoreReact|_l2dIgnoreReact', '忽略反应'),
                  (r'idleSet', '待机组集合')):
    hits = [i + 1 for i, l in enumerate(CL) if re.search(pat, l)]
    print(f'  {desc:<20} {len(hits):>3} 处')

# ⑥ 同一语义的多个判据
print(f'\n【⑥ 同一语义有几份实现（判据副本 = 漏改风险）】')
sem = {
    '是否 idle': [r'idleSet\.has', r"===\s*'idle'", r'isIdle'],
    '当前组': [r'mm\.state', r'currentGroup'],
    '曲线驱动': [r'_curveSetOf', r'__l2CommitCurveSet', r'__MOTION_CURVES'],
    'pins 写入': [r'actionStatePins', r'__actionStatePinsByModel'],
    '装扮 pin': [r'__costumePinsByModel', r'costumePins'],
}
for desc, pats in sem.items():
    tot = 0
    per = []
    for p in pats:
        c = len(re.findall(p, code))
        per.append(f'{p}={c}')
        tot += c
    print(f'  {desc:<12} 合计 {tot:>3}   细节: {", ".join(per)}')

print()
print('=' * 96)
print('【判读】')
print('=' * 96)
print('''  写者多 + 绕过者多 ⇒ 谁压谁靠优先级常量维持，改一处影响面不可见
  硬编码多 + 按模型分支 ⇒ 模型级行为分散在代码各处，必然"修一个坏一个"
  跳过表多 ⇒ 每份都是独立维护，新的特例要记得加进每一份
  同一语义多份实现 ⇒ 改语义要改 N 处，漏一处就是"有时生效有时不生效"''')
