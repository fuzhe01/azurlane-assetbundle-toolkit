#!/usr/bin/env python3
"""第 2 层最终版：判「是否真的被每帧钩子调用」。

## 为什么前一版全错
本页所有机制都定义在 `renderLive2D` 这**一个大函数体内**，
所以「定义位置」无法区分时机（全是 def-top）—— 9 条硬不匹配全是误报。

## 正确判据
真源 `stepParameter`（每帧）调了哪些函数 → 本页 `stateApply`（每帧钩子）里
是否**真的出现**那次调用（或等价的内联逻辑）。

```
frame 类真源函数:  updateStepData / updateActiveState / updateTrigger /
                   updateParameterUpdateFlag / updateGyro / updateDrag /
                   updateCircleDrag / updateReactValue / updateParameterValue /
                   updateRelationValue / checkReset
本页 stateApply 里的对应:
                   _timingOf      （updateStepData）
                   clickArmed     （updateActiveState）
                   type=10 钩子    （updateTrigger 的一部分）
                   _flagOn        （updateParameterUpdateFlag）
                   gyroTable ticker（updateGyro，独立 ticker）
                   dragDown       （updateDrag，独立 onMove）
                   react_pos ticker（updateReactValue，独立 ticker）
                   relMove/推进    （updateRelationValue）
                   l2dRevertStart （checkReset）
```
**⇒ 判据：`stateApply` 函数体内是否出现该 impl 名，或该 impl 有自己的帧钩子。**
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = ROOT + r'\gallery_src\index.html'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
TIM = ROOT + r'\docs\spec\l2d_map_timing.json'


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


def body_of(code, name):
    """取 `const name=(…)=>{…}` 或 `function name(…) {…}` 的函数体（括号配对）"""
    m = re.search(r'(?:const|let)\s+' + re.escape(name) + r'\s*=\s*\([^)]*\)\s*=>\s*\{', code)
    if not m:
        m = re.search(r'function\s+' + re.escape(name) + r'\s*\([^)]*\)\s*\{', code)
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    i = start
    while i < len(code):
        if code[i] == '{':
            depth += 1
        elif code[i] == '}':
            depth -= 1
            if depth == 0:
                return code[start:i + 1]
        i += 1
    return None


# 真源 frame 函数 → 本页在每帧上下文的等价标识（可能多个候选）
FRAME_EQUIV = {
    'updateStepData': ['_timingOf'],
    'updateActiveState': ['clickArmed'],
    'updateTrigger': ['__l2Type10Dbg', 'fireTrigger'],
    'updateParameterUpdateFlag': ['_flagOn'],
    'updateGyro': ['gyroTable'],
    'updateDrag': ['dragDown'],
    'updateCircleDrag': [],
    'updateReactValue': ['_reactPosRows'],
    'updateParameterValue': ['paramExec'],
    'updateRelationValue': ['relMove', '_relStateOf'],
    'checkReset': ['l2dRevertStart', '__l2RevertTween'],
}

# 本页每帧钩子：stateApply 本体 + 独立 ticker
def frame_contexts(code):
    ctx = {}
    sa = body_of(code, 'stateApply')
    ctx['stateApply'] = sa or ''
    # 独立 ticker：抓所有 app.ticker.add 的回调体
    # ⚠️ 上一版从 `add(` 之后开始计数，depth 初值为 0，遇到第一个 `)` 就以为是结束
    #    ⇒ ticker 体总长只有 94 字符（明显错）。
    # ⇒ 从 `add(` 的 `(` 开始计数（depth=1）。
    ticks = []
    for m in re.finditer(r'app\.ticker\.add\(', code):
        start = m.end() - 1          # 指向 `(`
        depth = 0
        i = start
        while i < len(code) and i < start + 30000:
            if code[i] == '(':
                depth += 1
            elif code[i] == ')':
                depth -= 1
                if depth == 0:
                    ticks.append(code[start:i + 1])
                    break
            i += 1
    ctx['tickers'] = '\n'.join(ticks)
    return ctx


def main():
    code = strip_comments(open(JS, encoding='utf-8').read())
    ctx = frame_contexts(code)

    print('=' * 92)
    print('第 2 层最终：真源 frame 函数是否真的在本页每帧上下文里')
    print('=' * 92)
    print(f'  stateApply 体长度: {len(ctx["stateApply"])} 字符')
    print(f'  独立 ticker 体总长: {len(ctx["tickers"])} 字符')
    print()

    ok, bad = [], []
    for fn, impls in FRAME_EQUIV.items():
        if not impls:
            bad.append((fn, '本页无等价实现（真缺口）'))
            continue
        hit = None
        for im in impls:
            if im in ctx['stateApply'] or im in ctx['tickers']:
                hit = im
                break
        if hit:
            ok.append((fn, hit))
        else:
            bad.append((fn, '候选 ' + str(impls) + ' 均不在每帧上下文'))

    print('【✅ 每帧上下文里存在】')
    for fn, im in ok:
        print(f'  {fn:<28} → {im}')
    print()
    print('【⊘ 不在每帧上下文（真缺口或映射错）】')
    for fn, why in bad:
        print(f'  {fn:<28} {why}')

    with open(TIM, 'w', encoding='utf-8') as f:
        json.dump({'frame_ok': [{'fn': a, 'impl': b} for a, b in ok],
                   'frame_bad': [{'fn': a, 'why': b} for a, b in bad]},
                  f, ensure_ascii=False, indent=1)
    print()
    print(f'  产物: {TIM}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
