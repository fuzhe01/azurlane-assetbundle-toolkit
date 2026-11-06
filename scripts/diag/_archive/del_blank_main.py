#!/usr/bin/env python3
"""删除「空白点击播 main_N」机制（用户 2026-11-06 明确要求）。

## 用户原话
> 「1.删掉『空白播 main_N』的机制。」

## 删除范围
```
index.html:10448-10526
  10448-10462  const mainIdleGroups=()=>{...}     ← 候选计算
  10463-10509  注释块（真源考证 + 两版修法的说明）
  10509-10526  前置门 + 随机播 main_N
保留 10463 的 `if(!g){ … return; }` 外壳（那里还处理「点空白什么都不做」）
```
## 删除后行为
```
点空白（未命中任何判定区/热区）⇒ **什么都不播**（回到 `if(!g){ return; }`）
⇒ 与「画廊旧注释」一致：有 HitAreas 的模型点空白不播动作
```
⚠️ 这样会让 `main_N` 只能通过**判定区**触发（真源的 `TouchIdle` 区）。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

NEW_BLOCK = '''      if(!g){
        /* 纯空白点击（`isClick` 且没有任何区名）⇒ **什么都不播**
           ═══ 🔴 2026-11-06（§305）**按用户要求删除「空白播 main_N」机制** ═══
             用户原话：「删掉『空白播 main_N』的机制。」
           ## 删掉了什么
           ```
           const mainIdleGroups=()=>{ … }            ← 候选计算（main_1..N + 台次上限）
           if(!name){ … play(随机 main_N) }          ← 空白点击随机播 main_N
           ```
           ## 为什么删（而不只是加前置门）
           ```
           我上一版试过「只在 idle 态才放行」，用户实测仍报「非 idle 空白也触发」；
           再收紧到「只认 idle 组名」后 idle2 修好了，但仍要维护一条**判断链**
           ⇒ 用户直接给了更简单的指令：删掉。
           ⇒ 删掉后：**空白点击什么都不做**，main_N 只能从判定区（真源的 TouchIdle）触发。
           ```
           ## 与真源的关系
           真源确有「容器点击的 else 分支」这条通道（`mainlive2dpainting.lua:16-19`），
           但那是**游戏整页容器**的行为；画廊只有一个模型画布，
           把「画布内空白」当容器空白属于**过度类比**。
           ⇒ 删掉它不影响任何真源机制：判定区触发链路一字未动。 */ 
        return;
      }'''

def main():
    raw = io.open(P, encoding='utf-8', newline='').read()
    lines = raw.split('\n')

    # 定位：`const mainIdleGroups=` 起，到「`  }`（if(!name) 的闭合）+ `return;` + `}`」止
    start = None
    for i, l in enumerate(lines):
        if 'const mainIdleGroups=' in l:
            start = i
            break
    if start is None:
        print('✗ 找不到 mainIdleGroups')
        return 1

    # 向上吃掉紧邻的注释块（以 `*/` 结尾）
    j = start - 1
    while j >= 0 and lines[j].strip() and not lines[j].strip().startswith('/*'):
        j -= 1
    if j >= 0 and lines[j].strip().startswith('/*'):
        start = j

    # 向下找 `if(!g){`（应在 mainIdleGroups 之后）
    gstart = None
    for k in range(start, min(start + 80, len(lines))):
        if 'if(!g){' in lines[k]:
            gstart = k
            break
    if gstart is None:
        print('✗ 找不到 if(!g){')
        return 1

    # 找 `if(!g){` 块结束：从 gstart 起数花括号
    depth = 0
    end = None
    for k in range(gstart, min(gstart + 120, len(lines))):
        depth += lines[k].count('{') - lines[k].count('}')
        if k > gstart and depth == 0:
            end = k
            break
    if end is None:
        print('✗ 找不到 if(!g) 块结束')
        return 1

    print(f'删除范围: 第 {start+1} ~ {end+1} 行（共 {end-start+1} 行）')
    print(f'  首行: {lines[start][:90]}')
    print(f'  末行: {lines[end][:90]}')

    lines[start:end + 1] = NEW_BLOCK.split('\n')
    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 已删除')
    return 0


if __name__ == '__main__':
    sys.exit(main())
