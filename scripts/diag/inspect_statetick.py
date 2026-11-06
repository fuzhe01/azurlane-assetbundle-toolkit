#!/usr/bin/env python3
"""§333 前置核实：stateTick 里到底有哪几块，删「装扮直写循环」会不会连带删掉 FOLLOW 计算。

## 背景（子代理 4f4dbb48 的实测）
```
默认模式    : total 1480, distinct callers **2**, commit 95.0%
?nostatepin=1: total 1425, distinct callers **1**, commit **100%**
⇒ 距「单一写入点」只剩 1 步
```
**但子代理明确警告：**
```
stateTick 里还有两块本轮没被 A/B 覆盖：
  · `actionState pins` 循环（负载里 action pins 为空 ⇒ 0 写入）
  · `COSTUME_FOLLOW` 计算
⇒ **只删装扮直写循环，FOLLOW 计算必须留在原处或搬进 stateApply**
   （B 组之所以仍绿，正是因为 FOLLOW 算出的 cs[sub] 被 stateApply 的 P_COSTUME 重放了）
```

## 本脚本做什么（只读盘点，不改代码）
```
① 打印 stateTick(L4310) 的完整结构（分几块、每块干什么）
② 标出「装扮 pin 直写」块与「COSTUME_FOLLOW」块的行号边界
③ 确认删除后者不影响前者
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', newline='').read().split('\n')

    # 定位 stateTick
    st = None
    for i, l in enumerate(lines):
        if re.match(r'\s*const stateTick\s*=', l):
            st = i
            break
    if st is None:
        print('✗ 找不到 const stateTick')
        return 1

    # 找它的结束（缩进回到同级 `};`）
    ind = len(lines[st]) - len(lines[st].lstrip())
    en = None
    for k in range(st + 1, min(st + 400, len(lines))):
        s = lines[k]
        if s.strip() == '};' and (len(s) - len(s.lstrip())) <= ind:
            en = k
            break
    print(f'stateTick: L{st+1} ~ L{en+1 if en else "?"}（{(en-st+1) if en else "?"} 行）')

    # 扫描块内的关键段落
    print('\n=== 内部关键段落 ===')
    KEYS = [
        ('COSTUME_FOLLOW', 'FOLLOW 联动计算'),
        ('_noStatePin', '§321 A/B 开关'),
        ('for(const k in cs)', '**装扮 pin 直写循环**（要删的）'),
        ('c2._savedParameters', '**直写快照**（要删的）'),
        ('setParameterValueById', '直写 core（要删的）'),
        ('actionStatePins', 'action pins 循环（未 A/B）'),
        ('drove', '曲线驱动判定'),
    ]
    end = en if en else st + 300
    for key, label in KEYS:
        hits = [i for i in range(st, min(end + 1, len(lines)) + 1) if key in lines[i]]
        if hits:
            print(f'  {label:<28} L{[h+1 for h in hits][:8]}')
        else:
            print(f'  {label:<28} （块内未出现）')

    # 打印装扮直写块的完整边界
    print('\n=== 装扮 pin 直写块（含前后 3 行）===')
    blk = [i for i in range(st, min(end + 1, len(lines)) + 1) if 'for(const k in cs)' in lines[i]]
    for h in blk:
        for k in range(max(st, h - 3), min(end + 1, h + 14)):
            mark = '>>' if k == h else '  '
            print(f'{mark} L{k+1}: {lines[k].strip()[:100]}')

    # FOLLOW 段落
    print('\n=== COSTUME_FOLLOW 段落 ===')
    fl = [i for i in range(st, min(end + 1, len(lines)) + 1) if 'COSTUME_FOLLOW' in lines[i]]
    for h in fl[:2]:
        for k in range(max(st, h - 2), min(end + 1, h + 10)):
            print(f'  L{k+1}: {lines[k].strip()[:100]}')
        break
    return 0


if __name__ == '__main__':
    sys.exit(main())