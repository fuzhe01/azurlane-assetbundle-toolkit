#!/usr/bin/env python3
"""决定性调查：`idle` 与 `idle9` 的 `Param352` 曲线**末值各是多少**。

## 已推翻的错误结论
我此前说「Param352 不被任何 motion3 驱动（0 命中）」—— **错**。
正确解析后：**38 个动作**都驱动它（含 `idle` / `idle9`），字段名是 `Id`，值 `'Param352'`。
（我上一次的扫描把 `Id` 当 `Target` 兜底，但取值逻辑有 bug，导致假阴性。）

## 现在要回答
```
idle.motion3.json  → Param352 末值 = ?   （运行时实测是 0）
idle9.motion3.json → Param352 末值 = ?   （运行时实测是 **1**）
```
**⇒ 若 idle9 曲线末值是 1、idle 曲线末值是 0，则「idle 一只鞋 / idle9 两只鞋」
   完全是真源行为，我们的产品层不该做任何事。**

## 本脚本（只读）
解析两个动作的 Param352 曲线，打印关键帧与末值，并对照 moc3 值域。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = 'ougen_8'
L2D = os.path.join(ROOT, 'Output', 'Live2D', MODEL)
MDIR = os.path.join(L2D, 'motion')

TARGET = 'Param352'
POSES = ['idle', 'idle2', 'idle3', 'idle4', 'idle5', 'idle7', 'idle8', 'idle9',
         'idle10', 'idle11', 'idle12', 'idle13', 'login', 'home', 'mail',
         'touch_drag1', 'touch_idle14', 'complete']


def curve_of(pose):
    p = os.path.join(MDIR, pose + '.motion3.json')
    if not os.path.isfile(p):
        return None
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        return None
    for c in (d.get('Curves') or []):
        cid = c.get('Id') or c.get('Target') or ''
        if str(cid).replace('Parameters/', '') == TARGET:
            return c
    return None


def keyframes(c):
    """把 Segments 解释成 (t, v) 列表。Segment 语义（Cubism motion3）：
       [0]=Linear [1]=Bezier [2]=Stepped [3]=InverseStepped
       结构: 首元素是段类型，其后跟 (time, value, ...control...) 点。
    """
    segs = c.get('Segments') or []
    if not segs:
        return []
    typ = segs[0]
    vals = segs[1:]
    pts = []
    if typ == 0:          # Linear: (t,v) 对
        for i in range(0, len(vals) - 1, 2):
            pts.append((vals[i], vals[i + 1]))
    elif typ == 1:        # Bezier: (t,v, c1t,c1v, c2t,c2v)
        i = 0
        while i + 1 < len(vals):
            pts.append((vals[i], vals[i + 1]))
            i += 6
    elif typ in (2, 3):   # Stepped / InverseStepped
        for i in range(0, len(vals) - 1, 2):
            pts.append((vals[i], vals[i + 1]))
    else:
        for i in range(0, len(vals) - 1, 2):
            pts.append((vals[i], vals[i + 1]))
    return pts


print('=' * 94)
print(f'① 各姿态 {TARGET} 曲线：段类型 / 关键帧数 / **末值**')
print('=' * 94)
print(f'  {"姿态":<16}{"段类型":<8}{"关键帧":<8}{"末值":<10}{"值集合"}')

summary = {}
for pose in POSES:
    c = curve_of(pose)
    if not c:
        print(f'  {pose:<16}{"无该曲线":<8}')
        summary[pose] = None
        continue
    segs = c.get('Segments') or []
    typ = segs[0] if segs else None
    pts = keyframes(c)
    last = pts[-1][1] if pts else None
    uniq = sorted(set(round(v, 3) for _, v in pts))
    summary[pose] = last
    print(f'  {pose:<16}{str(typ):<8}{len(pts):<8}{str(last):<10}{uniq[:6]}')

print()
print('=' * 94)
print('② 关键对比')
print('=' * 94)
a = summary.get('idle')
b = summary.get('idle9')
print(f'  idle  末值 = {a}')
print(f'  idle9 末值 = {b}')
print()
if a is not None and b is not None:
    if abs((a or 0) - (b or 0)) > 0.01:
        print(f'  ⇒ **两者末值不同**（{a} vs {b}）⇒ 「idle 一只鞋 / idle9 两只鞋」')
        print('     **就是真源行为**，产品层不该做任何事。')
    else:
        print('  ⇒ 两者末值相同 ⇒ 差异不是曲线直接给的，要看别处。')

print()
print('=' * 94)
print('③ 谁是 0、谁是 1（按末值分组）')
print('=' * 94)
zero = sorted(p for p, v in summary.items() if v is not None and abs(v) < 0.01)
one = sorted(p for p, v in summary.items() if v is not None and abs(v - 1) < 0.01)
other = sorted(p for p, v in summary.items() if v is not None and abs(v) > 0.01 and abs(v - 1) > 0.01)
print(f'  末值 ≈ 0: {zero}')
print(f'  末值 ≈ 1: {one}')
print(f'  其它:     {[(p, summary[p]) for p in other]}')
print()
print('=' * 94)
print('【结论】')
print('=' * 94)
print('''  · `Param352` **有** motion3 驱动（38 个动作），我此前的「0 命中」是扫描 bug。
  · 它的值由**每个动作自己的曲线**决定 ⇒ **产品层不应钉它**
    （§264 把 `COSTUME_DEFAULT_ON` 全局钉 1 才会把臀部特写粘住）。
  · 「idle 一只鞋 / idle9 两只鞋」若末值不同 ⇒ **真源如此，不是缺陷**。
''')
