#!/usr/bin/env python3
"""B 步：查「机制代码里有没有单模型/单参数特判」。

## 判据（必须剥注释后再查）
```
注释里的举例（如「实测 ougen_8/ButtHeart1 表现…」）= **允许**，那是取证记录
代码里的硬编码（如 `if(sk.key==='ougen_8') …`）= **禁止**，那是单模型特判
```
## 做法
```
① 剥注释 → 得到 code
② 在 code 里搜所有「已知模型名 / 已知参数名」
③ 逐条打印**所在行 + 上下文**，人工判定
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = ROOT + r'\gallery_src\index.html'
MAP = ROOT + r'\Output\gallery_v2\ship_l2d_map.json'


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


def main():
    raw = open(JS, encoding='utf-8').read()
    code = strip_comments(raw)

    # 从产物里取真实模型名（只取前若干，避免上千个噪声）
    m = json.load(open(MAP, encoding='utf-8'))
    models = sorted(m.keys())

    print('=' * 96)
    print('B 步：机制代码里的单模型/单参数特判核查（**剥注释后**）')
    print('=' * 96)
    print(f'  文件: {JS}')
    print(f'  剥注释前 {len(raw.splitlines())} 行 → 剥后 {len(code.splitlines())} 行')
    print()

    findings = []
    # ① 模型名
    for mm in models:
        # 只在「代码里」搜；要求前后不是标识符字符
        for mo in re.finditer(r'(?<![A-Za-z0-9_\-])' + re.escape(mm) + r'(?![A-Za-z0-9_])', code):
            a = max(0, mo.start() - 70)
            b = min(len(code), mo.end() + 70)
            ctx = code[a:b].replace('\n', '⏎')
            findings.append(('model', mm, ctx))

    # ② 我们这几轮用过的具体参数名
    params = ['ButtHeart1', 'KissShow', 'ShoseOff', 'touch_idle11', 'touch_idle12',
              'touch_idle24', 'Param352', 'MoveCamera']
    for p in params:
        for mo in re.finditer(r'(?<![A-Za-z0-9_])' + re.escape(p) + r'(?![A-Za-z0-9_])', code):
            a = max(0, mo.start() - 70)
            b = min(len(code), mo.end() + 70)
            ctx = code[a:b].replace('\n', '⏎')
            findings.append(('param', p, ctx))

    if not findings:
        print('  ✅ 代码（剥注释后）里**没有**任何模型名/具体参数名的硬编码')
    else:
        print(f'  ⚠️ 代码里出现 {len(findings)} 处，逐条列出（需人工判定是"参数名常量"还是"特判"）：')
        print()
        for kind, name, ctx in findings:
            print(f'  [{kind}] {name}')
            print(f'        …{ctx}…')
            print()

    # ③ 额外：查所有 `sk.key ===` / `sk.key==` 这种按模型分支
    print('=' * 96)
    print('按模型分支的写法（`sk.key` 参与比较）')
    print('=' * 96)
    hits = [i for i, l in enumerate(code.split('\n'))
            if re.search(r'sk\.key\s*[=!]=', l) or re.search(r'===\s*sk\.key', l)]
    if not hits:
        print('  ✅ 无「按 sk.key 值分支」的写法')
    else:
        for i in hits:
            print(f'  {i + 1}: {code.split(chr(10))[i].strip()[:100]}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
