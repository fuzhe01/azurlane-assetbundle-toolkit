#!/usr/bin/env python3
"""B 阶段的 R1 影响面盘点：把「6px」改成真源「30px + 0.5s」会影响什么。

## 真源（Lua 原文，live2ddrag.lua:1413-1414）
```lua
slot1 = math.abs(mouseInputUp.x - mouseInputDown.x) < 30
    and math.abs(mouseInputUp.y - mouseInputDown.y) < 30
slot2 = mouseInputUpTime - mouseInputDownTime < 0.5
```
⇒ 点击 = **X 位移 < 30 且 Y 位移 < 30 且 时长 < 0.5s**

## 现状（gallery_src/index.html）
```
const isDrag = moved >= 6;        ← 6px 分界，且不看时长
```

## 差异带来的行为变化
| 场景 | 现状（6px） | 真源（30px+0.5s） |
|---|---|---|
| 位移 6~29px，<0.5s | 当作**拖动** | 当作**点击** |
| 位移 <6px，>0.5s（长按不动） | 当作**点击** | 当作**点击**（时长只影响点击 vs 拖动，都算？需看 game 的 down 分支）|
| 位移 ≥30px | 拖动 | 拖动 |

⚠️ **注意 `0.5s` 的真实作用**：游戏里 `slot2` 只参与「是不是点击」，
   超时 ⇒ `setAbleWithFlag(false)` ⇒ **不触发**（既不是点击也不是拖动）。

## 本脚本要量
1. 现有代码里 `moved>=6` 出现几处、各是什么语义
2. 有多少互动区是「窄带型」（如分屏线），改 30px 会不会吞掉它们
3. `_coolBlocked`（冷却）现状与真源 `limit_time` 的差异

用法:
  py -3 scripts/diag/b_impact_audit.py
"""
import os
import re
import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    src = open(HTML, encoding='utf-8').read()
    lines = src.split('\n')

    print('=' * 92)
    print('B 阶段 R1 影响面盘点：6px → 30px + 0.5s')
    print('=' * 92)

    # ---------- 1. 现有 moved 阈值 ----------
    print('\n【1】现有 `moved` 阈值用法')
    for i, l in enumerate(lines):
        if re.search(r'moved\s*(>=|<)\s*\d', l) or 'moved=' in l:
            print(f'  {i+1:5d}| {l.strip()[:120]}')

    # ---------- 2. moved 的赋值点 ----------
    print('\n【2】`moved` 的赋值（距离怎么算的）')
    for i, l in enumerate(lines):
        if re.search(r'moved\s*=', l):
            print(f'  {i+1:5d}| {l.strip()[:120]}')

    # ---------- 3. 时长信息是否存在 ----------
    print('\n【3】是否记录了按下时长（真源需要 0.5s 判据）')
    found = []
    for i, l in enumerate(lines):
        if re.search(r'performance\.now\(\)|Date\.now\(\)|_downT|downTime', l):
            found.append((i + 1, l.strip()[:110]))
    for ln, t in found[:12]:
        print(f'  {ln:5d}| {t}')
    if not found:
        print('  ⇒ **没有记录按下时刻** ⇒ 无法实现 0.5s 判据，需新增')

    # ---------- 4. 冷却现状 ----------
    print('\n【4】冷却 `_coolBlocked` 现状')
    i = src.find('const _coolBlocked')
    if i > 0:
        ln = src.count('\n', 0, i) + 1
        seg = src[i:i + 1200]
        for k, l in enumerate(seg.split('\n')[:30]):
            print(f'  {ln+k:5d}| {l[:120]}')
    else:
        print('  ⇒ 未找到')

    # ---------- 5. 窄带型互动区（对阈值敏感） ----------
    print('\n【5】窄带型互动区（分屏线之类，30px 可能吞掉）')
    for i, l in enumerate(lines):
        if 'splitHitAt' in l or 'splitDown' in l:
            t = l.strip()[:110]
            if t:
                print(f'  {i+1:5d}| {t}')

    # ---------- 6. 结论 ----------
    print('\n' + '=' * 92)
    print('【结论】')
    print('  真源判据：X<30 且 Y<30 且 时长<0.5s ⇒ 点击；否则拖动')
    print('  但游戏的「超时不触发」语义需要额外确认（`setAbleWithFlag(false)` 分支）')
    print()
    print('  ⚠️ **风险点**：')
    print('   · 现有 6px 是「已验收行为」，改 30px 会改变大量点击判定')
    print('   · 分屏线是窄带型，30px 可能让它更容易被当成点击 ⇒ 吞掉拖动')
    print('   · 无按下时刻记录 ⇒ 0.5s 判据需新增状态')
    print()
    print('  ⇒ 建议：先只加「时长 < 0.5s」这一条（不改距离阈值），')
    print('     它是纯新增判据，不改变任何现有 6px 行为。')
    print('     距离阈值 6→30 单独作为第二步，需用户确认。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
