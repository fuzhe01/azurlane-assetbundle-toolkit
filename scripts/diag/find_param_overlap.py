#!/usr/bin/env python3
"""判「视线跟随（L4643/4693）」与「paramExec」是否写**同一批参数**（阶段 2 第二步）。

## 为什么要这一条
```
记账钩子实测（§317）：
  总写入 771 次，走 paramExec.commit 仅 338 次 = 44%
  直写调用点 6 个：口型2 / 反应1 / 视线2 / commit1

静态定位：
  L4451/4452  口型 ParamMouthOpenY/ParamMouthOpen
  L4576       反应 react_pos 系列
  L4643       视线跟随
  L4693       视线跟随 + **额外直写 core._savedParameters[ix]=v**
  L7794       paramExec.commit

⇒ 若「视线跟随」与「paramExec 的呼吸层」写同一批参数（ParamAngleX/Y…）
  就是**真冲突**（谁最后写谁赢，且顺序取决于 ticker 优先级）
```

## 本脚本判据
```
① 从源码抽「视线表 LOOK_DEFAULT / __l2LookTable」用的参数名
② 从源码抽「applyBreathFor」用的参数名
③ 求交集 ⇒ 交集非空 = 真冲突
④ 再从源码抽 paramExec.put 的所有调用点，看有没有写这些参数
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def strip_comments(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                break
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


def main():
    src = open(P, encoding='utf-8').read()
    code = strip_comments(src)

    # ① 视线表参数
    print('=' * 96)
    print('① 视线跟随用的参数名')
    print('=' * 96)
    look = set()
    m = re.search(r'LOOK_DEFAULT\s*=\s*(\[[^\]]*\])', code, re.S)
    if m:
        look = set(re.findall(r'Param[A-Za-z0-9_]+', m.group(1)))
        print(f'  LOOK_DEFAULT 里的: {sorted(look)}')
    else:
        print('  未找到 LOOK_DEFAULT 字面量')
    # lookTable 动态来源：从 looktable json 读？先看有没有硬编码
    for m2 in re.finditer(r'(lookTable|__l2LookTable)', code):
        seg = code[max(0, m2.start() - 200):m2.start() + 300]
        hits = set(re.findall(r'Param[A-Za-z0-9_]+', seg))
        if hits:
            look |= hits
    print(f'  合计 {len(look)} 个: {sorted(look)}')

    # ② 呼吸层参数
    print('\n' + '=' * 96)
    print('② 呼吸层（applyBreathFor）用的参数名')
    print('=' * 96)
    breath = set()
    i = code.find('function applyBreathFor')
    if i < 0:
        i = code.find('applyBreathFor=')
    if i >= 0:
        seg = code[i:i + 2500]
        breath = set(re.findall(r'Param(?:Angle[XYZ]|BodyAngle[XYZ]|Breath)', seg))
        print(f'  {sorted(breath)}')
    else:
        print('  未找到 applyBreathFor 函数体')
        # 退而求其次：全局搜 ParamAngle 的所有出现点上下文
    if not breath:
        breath = set(re.findall(r'Param(?:Angle[XYZ]|BodyAngle[XYZ])', code))
        print(f'  退回全局搜索: {sorted(breath)}')

    # ③ 交集
    print('\n' + '=' * 96)
    print('③ 交集（真冲突判据）')
    print('=' * 96)
    inter = look & breath
    print(f'  视线 ∩ 呼吸 = {sorted(inter) if inter else "（空）"}')
    if inter:
        print('  ⇒ **真冲突**：同一参数被两条直写通道写 ⇒ 谁后写谁赢')
    else:
        print('  ⇒ 无直接交集（但要再看是否有其它通道写这些）')

    # ④ paramExec.put 的调用点写了哪些参数
    print('\n' + '=' * 96)
    print('④ paramExec.put 的调用点（前 20）与所写参数')
    print('=' * 96)
    puts = []
    for m3 in re.finditer(r'paramExec\.put\(', code):
        ln = code[:m3.start()].count('\n') + 1
        seg = code[m3.start():m3.start() + 130].replace('\n', ' ')
        puts.append((ln, seg))
    print(f'  共 {len(puts)} 处')
    for ln, seg in puts[:20]:
        print(f'    L{ln}: {seg[:110]}')

    # ⑤ 明显写角度参数的通道
    print('\n' + '=' * 96)
    print('⑤ 哪些通道写 ParamAngle* / ParamBodyAngle*（按 ticker/事件归属）')
    print('=' * 96)
    for m4 in re.finditer(r'(ParamAngle[XYZ]|ParamBodyAngle[XYZ])', code):
        ln = code[:m4.start()].count('\n') + 1
        ctx = code[max(0, m4.start() - 90):m4.start() + 60].replace('\n', ' ')
        print(f'  L{ln}: …{ctx[-120:]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())