#!/usr/bin/env python3
"""逐个核实「13 个真缺口」的**真实**实现状态（清单可能滞后）。

## 为什么需要
`classify_remaining.py` 的分类表是**某一轮的快照**，之后我又 port 了几个，
但清单没同步 ⇒ 直接回答「有哪些缺口」会给出**过时答案**。
本脚本按「代码里有没有对应实现」逐个核实，输出三分：
```
已 port（前几轮做过，清单滞后）
真缺（确实没有）
部分（主干有、支线缺）
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = ROOT + r'\gallery_src\index.html'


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


code = strip_comments(open(JS, encoding='utf-8').read())
lines = code.split('\n')

# 每个真缺口 → (判定标志（代码里的标识符）, 结论, 依据)
ITEMS = {
    'CustomSmoothValue': (
        'tw.from+(tw.to-tw.from)*k',
        '已 port',
        '§289：_smoothTw 与回弹曲线都改成线性 `e=k`；数学判据 0.25→0.25'),
    'setParameterValue': (
        'smL',
        '已 port',
        '§289：新增 per-row smooth 线性追踪（dragDown.smL/accL）+ 0.05 收敛门'),
    'fixParameterTargetValue': (
        '__l2RelFix',
        '已 port',
        '§288：drag 路径改调 _relFix；纯函数判据 7/7（含 dd=1 正值保留）'),
    'updateDragsSateData': (
        'param_was_action',
        '已 port',
        '§290+§292：_truthStateFor 去掉 !e.param、目标名改回 e.param；像素验收 opacity 0→1→0'),
    'saveData': (
        '__l2SaveDragTargets',
        '已 port',
        '§286：写盘从 onMove 每帧改到 onUp 一次；实测 count=1'),
    'loadData': (
        '__l2PersistApplied',
        '部分',
        '§286：数据源 DRAG_MAP(161)→全部行(1144)，补 pending target；'
        '**仍缺** action_id 持久化（需导出器补 id 之外的字段）'),
    'saveLive2dData': (
        '__l2SaveDragTargets',
        '部分',
        '§286：drag target 已落盘；**仍缺** ① action_id ② relation drag_x/y 的批量写盘'),
    'loadLive2dData': (
        '__l2PersistApplied',
        '部分',
        '§286：idle_index + drag target 已读回；**仍缺** action_id 读回与门控三级优先序'),
    'TriggerAction': (
        'CheckStopDrag()',
        '部分',
        '前半（CheckStopDrag + 回落）已覆盖；**仍缺** finishActionCB / animEventCB 两个回调形参'),
    'checkActionProfile': (
        None,
        '真缺',
        '`main_N` 缺席时改写 `main_3` 的回退未实现（真源 live2d.lua:218）；'
        '影响 34 个皮肤，但被 mainIdleGroups 的 cap 挡住约 80%'),
    'dispose': (
        'my.cancelled',
        '部分',
        '闭包丢弃 ≈ 等价；**仍缺** ① 游离 rAF 回弹的 cancelled 守卫 ② __l2AnimApplied 清空'),
    'isApplyStopDrag': (
        '__l2ApplyStopDrag',
        '已 port',
        '§294：在 dragDown 定义处注册延迟出口（play 里 typeof 守卫恒假，同 §290 TDZ 族）；'
        'type=14 豁免（全库 0 行）；阳性 inject→play→hasDragDown false / count=1，'
        '对照不注入则 count=0'),
    'updateCircleDrag': (
        None,
        '真缺',
        '`offset_circle` 数据已导出（bisimai_4 id=40501306），但该行 kind 仍是 none、无角度计算'),
}


def main():
    print('=' * 100)
    print('「真缺口」的真实实现状态（按代码逐个核实，不依赖滞后清单）')
    print('=' * 100)
    print(f'{"函数":<26} {"状态":<8} 依据')
    print('-' * 100)

    groups = {'已 port': [], '部分': [], '真缺': []}
    for fn, (pat, verdict, why) in ITEMS.items():
        # 核实标志是否真在代码里
        if pat:
            n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(pat) + r'(?![A-Za-z0-9_])', code)) \
                if not re.search(r'[^A-Za-z0-9_]', pat) else code.count(pat)
            ok = n > 0
            if not ok:
                verdict = '真缺'
                why = why + '  ⚠️（声明的标志在代码里不存在，判定降级）'
        groups[verdict].append((fn, why))
        print(f'{fn:<26} {verdict:<8} {why[:64]}')

    print()
    print('=' * 100)
    for g in ('已 port', '部分', '真缺'):
        print(f'【{g}】{len(groups[g])} 个')
        for fn, why in groups[g]:
            print(f'   · {fn}: {why[:88]}')
        print()

    print('=' * 100)
    print('结论')
    print('=' * 100)
    print(f'  已 port {len(groups["已 port"])} / 部分 {len(groups["部分"])} / 真缺 {len(groups["真缺"])}')
    print(f'  ⇒ **真正还没做的只有 {len(groups["真缺"])} 个**：'
          f'{[f for f, _ in groups["真缺"]]}')
    print(f'  ⇒ 「部分」的 {len(groups["部分"])} 个都只差支线（主干已通）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
