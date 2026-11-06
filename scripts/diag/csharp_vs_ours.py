#!/usr/bin/env python3
"""把「C# 接口 → 我们的对应物」做成**人工可复核的两栏表**（不用启发式匹配）。

## 上一版的错
```
`il2cpp_live2dchar_wrap.py` 用「去掉 get_/set_ 前缀后与 __l2* 出口做子串匹配」
⇒ 把 `SetParameterValue` 判成「✗ 我们完全没有」
⇒ 但我们**有** `paramExec.put(pid,v,prio)` + `core.setParameterValueById` ⇒ **假缺口**
```

## 本版做法（不猜，人工声明）
```
对每个 C# 接口，我们**显式声明**对应物（或声明"无"），
并且每条声明都要能在代码里 grep 到证据
⇒ 输出两栏表：C# 接口 | 我们的对应物（含证据行号）| 状态
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
OUT = os.path.join(ROOT, 'docs', 'spec', 'csharp_vs_ours.md')

# ── 人工声明的映射表（每条必须有证据模式，能在代码里 grep 到）──
MAPPING = [
    # (C# 接口, 我们的对应物说明, 证据正则, 状态: have/partial/none)
    ('SetParameterValue', 'paramExec + commit 的唯一写入', r'core\.setParameterValueById\(pid, v\)', 'have'),
    ('AddParameterValue', '**没有真正实现** —— commit 里故意不执行 Additive/Multiply',
     r'if\(c\.blend===BLEND_ADDITIVE \|\| c\.blend===BLEND_MULTIPLY\)\{', 'partial'),
    ('ChangeParameterData', '**没有** —— 真源每帧批量改参数数据，我们是逐参数 put',
     r'paramExec\.commit\(core\)', 'partial'),
    ('SetParaRange', '**没有** —— 我们不做参数值域设置（core 自己有 min/max）', r'====', 'none'),
    ('RefreshParameterStore', '_wdvSkipIdx + _saveParamsHook（手搓，非官方组件）',
     r'_wdvSkipIdx', 'partial'),
    ('GetTouchPart', '__l2GetTouchPart（已实现，arr=TouchSpecial/Head/Body）',
     r'const GetTouchPart=', 'have'),
    ('SetTouchParts', '硬编码三部位（真源读 assistantinfo.assistantTouchParts）',
     r"const arr=\['TouchSpecial','TouchHead','Body'\]|const arr=\['TouchSpecial','TouchHead','TouchBody'\]", 'have'),
    ('GetDragPart / SetDragParts', 'hitAreas 补全 TouchDrag*（已实现）',
     r'补全 moc3 里未登记的 TouchDrag', 'have'),
    ('GetDrawablePart', 'geomOf / _partIds 相关', r'geomOf', 'partial'),
    ('SetCenterPart', '**没有** —— 分屏线的中心部件切换', r'====', 'none'),
    ('SetAction', 'play() → mm.startMotion', r'mm\.startMotion\(g', 'have'),
    ('SetReactMotions', '**未核实**（可能是 idleActions 那套）', r'====', 'unknown'),
    ('IgonreReactPos', '_l2dIgnoreReact / lockReact', r'_l2dIgnoreReact', 'partial'),
    ('FixedReactRange', '**没有**', r'====', 'none'),
    ('SetMouseInputActions', 'pointerdown/up 事件（我们自己挂的）',
     r"addEventListener\('pointerdown'", 'have'),
    ('get_Additive / get_BlendAdditive', 'MODE_TO_BLEND + BLEND_ADDITIVE 常量（只是标签）',
     r'const BLEND_OVERRIDE=0, BLEND_ADDITIVE=1', 'partial'),
    ('get_DefaultValue / get_MaximumValue / get_MinimumValue', 'core.getParameterDefaultValue 等',
     r'core\.getParameterDefaultValue', 'have'),
]


def main():
    html = open(HTML, encoding='utf-8').read()
    lines = html.split('\n')

    def find_evidence(pat):
        if pat == '====':
            return None
        for i, l in enumerate(lines):
            if re.search(pat, l):
                return i + 1, l.strip()[:90]
        return None

    print('=' * 100)
    print('C# 接口 vs 我们的实现（人工声明 + 可 grep 证据）')
    print('=' * 100)

    rows = []
    for csharp, ours, pat, status in MAPPING:
        ev = find_evidence(pat)
        if status in ('have', 'partial') and ev is None:
            # 声明为有，但 grep 不到 ⇒ 降级为 none 并标记「证据缺失」
            status = 'none-evidence-missing'
        rows.append((csharp, ours, ev, status))
        mark = {'have': '✅', 'partial': '⚠️', 'none': '❌',
                'unknown': '?', 'none-evidence-missing': '❌(无证据)'}[status]
        evtxt = f'L{ev[0]}' if ev else '—'
        print(f'\n  {mark} {csharp}')
        print(f'     我们的: {ours}')
        print(f'     证据:   {evtxt}' + (f'  {ev[1]}' if ev else ''))

    from collections import Counter
    c = Counter(r[3] for r in rows)
    print('\n' + '=' * 100)
    print('【统计】')
    for k, v in c.items():
        print(f'  {k:<24} {v}')
    print('=' * 100)

    # 写盘
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('# C# (Live2dCharWrap) 接口 vs 我们的实现\n\n')
        f.write('判据：人工声明对应物 + 必须能在 `gallery_src/index.html` grep 到证据行号。\n')
        f.write('声明为 have/partial 但 grep 不到 ⇒ 自动降级为 **none-evidence-missing**。\n\n')
        f.write('| C# 接口 | 我们的对应物 | 证据行 | 状态 |\n|---|---|---|---|\n')
        for csharp, ours, ev, status in rows:
            evtxt = f'L{ev[0]}' if ev else '—'
            f.write(f'| `{csharp}` | {ours} | {evtxt} | **{status}** |\n')
        f.write('\n## 统计\n')
        for k, v in c.items():
            f.write(f'- {k}: {v}\n')
    print(f'\n已写盘 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
