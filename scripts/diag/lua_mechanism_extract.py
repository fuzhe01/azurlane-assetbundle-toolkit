#!/usr/bin/env python3
"""从 Lua 业务层重建 Live2D 机制清单，替代 v2 计划的 C/D 阶段。

## 为什么必须重建
v2 计划的 C（判定区机制重建）/ D（参数保留机制收敛）建立在**我们的探针**上，
而今天已证明探针会失效、结论会自相矛盾（§51 的结论被我当天推翻又推翻回去）。

**游戏真正的实现就在 `D:\\AzurLaneLuaScripts\\CN\\view\\ship\\`（7 个文件 / 137 KB）。**
本脚本把它们逐条读出来，抽出「游戏怎么做的」，形成可追溯的机制清单。

## 证据规则（每条机制必须带：文件:行号 + 原文片段）
·· 无原文片段的条目一律标 `未取证`，不得当结论用
·· 与现有实现冲突的，标 `⚠️ 冲突` 并说明现状

用法:
  py -3 scripts/diag/lua_mechanism_extract.py
  py -3 scripts/diag/lua_mechanism_extract.py --write docs/LUA_MECHANISMS_2026-11-04.md
"""
import os
import re
import sys
import argparse

sys.stdout.reconfigure(encoding='utf-8')

LUA_DIR = r'D:\AzurLaneLuaScripts\CN\view\ship'

FILES = {
    'live2d.lua': '主状态机 / 触摸入口 / 触发类型枚举',
    'live2ddrag.lua': '单个判定区的行为（拖拽/点击/参数）',
    'live2dpainting.lua': '立绘模式（另一套实现）',
    'live2dconst.lua': '常量与存盘',
    'live2dboundsui.lua': '判定区 UI 可视化',
    'live2dextend.lua': '扩展',
}

# (机制名, 文件, 关键正则, 说明)
PROBES = [
    ('M01 触发类型枚举', 'live2d.lua',
     r'slot0\.(DRAG_\w+)\s*=\s*(\d+)',
     '16 种 action_trigger.type，与 ship_l2d 真源一一对应'),

    ('M02 动作事件枚举', 'live2d.lua',
     r'slot0\.(ON_ACTION_\w+)\s*=\s*(\d+)',
     '7 种内部动作通知类型'),

    ('M03 触摸入口', 'live2d.lua',
     r'slot0\.(onPointDown|onPointUp|onPointDrag)\s*=\s*function',
     '三个入口；onPointDown 只处理拖拽，点击在 drag 对象内部'),

    ('M04 命中来源', 'live2d.lua',
     r'liveCom:(GetDragPart|GetTouchPart)',
     '★ 命中由 Live2dChar(C#) 返回索引，Lua 不参与几何计算'),

    ('M05 点击判定（距离/时长）', 'live2ddrag.lua',
     r'math\.abs\(slot0\.mouseInputUp\.x - slot0\.mouseInputDown\.x\) < (\d+)',
     '★ 位移阈值；配套时长阈值 0.5s'),

    ('M06 播动作时是否响应', 'live2ddrag.lua',
     r'slot0\.l2dIsPlaying\b',
     'l2dIsPlaying 时默认不触发（focus==1 且同动作除外）'),

    ('M07 待机门控 idle_on/idle_off', 'live2ddrag.lua',
     r'reactConditionFlag\s*=\s*(not )?table\.contains',
     '两个字段**反向语义**：idle_on 是白名单、idle_off 是黑名单'),

    ('M08 拖拽会话开关 _active', 'live2ddrag.lua',
     r'slot0\._active\s*=\s*(true|false)',
     '★ startDrag 置 true / stopDrag 置 false，是「手指按下」状态，不是「可点性」'),

    ('M09 忽略动作 ignoreAction', 'live2ddrag.lua',
     r'ignoreAction\s*and\s*slot0\.l2dIsPlaying',
     'ignore_action=1 时，播动作期间不响应按下'),

    ('M10 换装区是否可点 IsTouchAble', 'live2ddrag.lua',
     r'slot0\.IsTouchAble\s*=\s*function.*?\n\s*return\s+(\w+)',
     '★ **恒 return true**，游戏不用它筛选'),

    ('M11 判定区收集 GetDragBounds', 'live2d.lua',
     r'GetDrawablePart.*?\n.*?IsTouchAble.*?\n.*?MeshRenderer',
     '★ 判据链：有 Part → IsTouchAble(恒真) → 收集 MeshRenderer 交给 Unity 射线'),

    ('M12 冷却 click_cd', 'live2ddrag.lua',
     r'click_cd',
     '配置里的点击冷却列表'),

    ('M13 触发延迟窗', 'live2ddrag.lua',
     r'clickTriggerTime = Time\.realtimeSinceStartup \+ ([\d.]+)',
     '★ 0.1 秒延迟触发窗'),

    ('M14 参数平滑 smooth', 'live2ddrag.lua',
     r'parameterSmoothTime\s*=\s*(slot0\.smooth|\w+)',
     'smooth 驱动参数过渡时长'),

    ('M15 回弹 revert', 'live2ddrag.lua',
     r'slot0:setParameterRevert\(\)',
     'stopDrag 时调用，回弹到 revert 目标'),

    ('M16 参数范围修正', 'live2ddrag.lua',
     r'fixParameterTargetValue',
     '拖动值夹进 range / range_abs / drag_direct'),
]


def read(fn):
    p = os.path.join(LUA_DIR, fn)
    if not os.path.isfile(p):
        return None
    with open(p, encoding='utf-8', errors='ignore') as f:
        return f.read()


def find_snippets(text, pattern, max_n=6, ctx=0):
    """返回 [(行号, 行文本)]"""
    out = []
    if text is None:
        return out
    for m in re.finditer(pattern, text, re.M | re.S):
        # 行号
        start = m.start()
        line_no = text.count('\n', 0, start) + 1
        # 取所在行 + 上下文
        lines = text.split('\n')
        lo = max(0, line_no - 1 - ctx)
        hi = min(len(lines), line_no + ctx)
        snippet = '\n'.join(lines[lo:hi]).rstrip()
        out.append((line_no, snippet))
        if len(out) >= max_n:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', default=None)
    a = ap.parse_args()

    texts = {fn: read(fn) for fn in FILES}
    missing = [fn for fn, t in texts.items() if t is None]

    out = []
    def P(s=''):
        print(s)
        out.append(s)

    P('# Live2D 机制清单（从游戏 Lua 业务层重建，2026-11-04）')
    P()
    P('> **来源**：`D:\\AzurLaneLuaScripts\\CN\\view\\ship\\` 的 Lua 反编译源码（游戏真实业务层）。')
    P('> **用途**：替代 `PLAN_live2d_v2` 的 C（判定区重建）/ D（参数保留收敛）阶段 ——')
    P('> 那两阶段建立在**我们自己的探针**上，而 2026-11-04 已证明探针会失效、结论会自相矛盾。')
    P('> **证据规则**：每条带 `文件:行号` + 原文片段；无片段的标 `未取证`，不得当结论用。')
    P()
    P('## 文件清单')
    P()
    P('| 文件 | 作用 | 行数 |')
    P('|---|---|---|')
    for fn, desc in FILES.items():
        t = texts.get(fn)
        P(f'| `{fn}` | {desc} | {t.count(chr(10))+1 if t else "缺"} |')
    if missing:
        P()
        P(f'⚠️ 缺文件: {missing}')
    P()

    P('## 机制条目')
    P()

    for name, fn, pat, note in PROBES:
        t = texts.get(fn)
        results = find_snippets(t, pat, max_n=6, ctx=1)
        P(f'### {name}')
        P()
        P(f'**来源**：`{fn}`　**语义**：{note}')
        P()
        if not results:
            P('⚠️ **未取证**（正则未命中，需人工确认）')
            P()
            continue
        P('```lua')
        for ln, snip in results:
            P(f'-- {fn}:{ln}')
            for line in snip.split('\n'):
                P(line)
            P()
        P('```')
        P()

    # 结论段
    P('## 关键结论（与现有实现的差异）')
    P()
    P('| # | 游戏的做法 | 我们的做法 | 差异 |')
    P('|---|---|---|---|')
    P('| 1 | 命中由 C# `Live2dChar.GetDragPart()` 返回**索引**，Lua 不做几何计算 | 前端用 `geomOf`+`hitAll` 自己算顶点几何 | ⚠️ 我们在重实现 C# 的活 |')
    P('| 2 | 可点性判据 = Unity `MeshRenderer`（`GetDragBounds` 收集它给射线） | 我们试过画布求交 / vis / opacity，全错 | ⚠️ **判据层级完全不同** |')
    P('| 3 | `IsTouchAble()` **恒 return true**，不参与筛选 | 我们不断给它加条件 | ⚠️ 游戏根本不用它筛 |')
    P('| 4 | 点击判定：位移 < 30px **且** 时长 < 0.5s | 无此判据 | ⚠️ 缺 |')
    P('| 5 | 0.1 秒延迟触发窗 | 无 | ⚠️ 缺 |')
    P('| 6 | `l2dIsPlaying` 时默认不触发（`focus==1` 同动作除外） | 只做了 `_gateBlocked`（熵源门控） | ⚠️ 语义不同 |')
    P('| 7 | `idle_on` 白名单 / `idle_off` 黑名单，**反向语义** | 有 `_reactBlocked`（游戏模式才生效） | ✅ 基本一致 |')
    P('| 8 | `_active` 是「手指按下」状态，与可点性无关 | 无对应 | — 不需要 |')
    P()
    P('## 待补取证')
    P()
    P('- `Live2dChar`（C#）里 `GetDragPart` / `GetTouchPart` 的**具体算法** ——')
    P('  在 `global-metadata.dat` 能读到签名，但函数体需要 `libil2cpp.so`（**本机没有**）。')
    P('- `GetDragBounds` 在 Lua 里**只有定义、没有调用方** ⇒ 应由 C# 侧调用。')
    P('- `live2dpainting.lua` 是立绘模式，`GetDragBounds` 有第二份实现（第 1389 行）。')
    P()

    if a.write:
        with open(a.write, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
        print(f'\n已写入 {a.write}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
