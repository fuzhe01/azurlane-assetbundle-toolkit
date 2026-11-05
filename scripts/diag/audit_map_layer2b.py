#!/usr/bin/env python3
"""第 2 层收紧：用**定义位置所在的作用域**判定时机，不用 ±900 字符窗口。

## 为什么必须收紧（上一版的问题）
±900 字符窗口会把同一函数体内的所有上下文都算进去：
```
`stopDrag → onUp` 被判成 ['click','downev','frame','load','moveev','upev']  ← 6 种
```
那是**因为 onUp 函数很大**，窗口覆盖了它内部引用的所有东西。

## 新判据：只取**最近的外层函数**
```
① 找 impl 的定义位置（`const impl=` 或 `function impl(`）
② 从定义位置向上找**最近的外层具名函数/事件回调**（`const X=(...)=>{` / `addEventListener('ev',X)`）
③ 该外层函数的身份就是「时机」
```
"""
import json
import os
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


# 本页「时机」标记（按外层函数名/事件名）
CTX_MAP = {
    'onDown': 'downev', 'onUp': 'upev', 'onMove': 'moveev', 'onCancel': 'upev',
    'stateApply': 'frame', 'fireTrigger': 'click', 'play': 'click',
    '_fallbackOnce': 'upev', 'initProgressBar': 'load', 'loadShipL2dMap': 'load',
    'onLoad': 'load',
}


def find_defs(code, impl):
    """impl 的定义位置（多个）"""
    pats = [
        r'(?:const|let|var)\s+' + re.escape(impl) + r'\s*=',
        r'function\s+' + re.escape(impl) + r'\s*\(',
        r'window\.' + re.escape(impl) + r'\s*=',
        r"defineProperty\(window,'" + re.escape(impl) + r"'",
    ]
    pos = []
    for p in pats:
        for m in re.finditer(p, code):
            pos.append(m.start())
    return pos


def outer_ctx(code, pos):
    """从 pos 向上找最近的外层具名函数/事件绑定"""
    before = code[max(0, pos - 4000):pos]
    # 找所有 `const NAME=(` / `function NAME(` / `const NAME=function`
    cands = []
    for m in re.finditer(r'(?:const|let|function)\s+(\w+)\s*(?:=\s*(?:async\s*)?(?:\(|function))', before):
        cands.append((m.start(), m.group(1)))
    # 找事件绑定
    for m in re.finditer(r"(?:addEventListener\('(\w+)'|\bon(pointer\w+)\s*=)", before):
        cands.append((m.start(), 'evt:' + (m.group(1) or m.group(2))))
    if not cands:
        return None, None
    cands.sort()
    last = cands[-1]
    return last[1], len(before) - last[0]


def main():
    code = strip_comments(open(JS, encoding='utf-8').read())
    nm = json.load(open(NM, encoding='utf-8'))

    rows = []
    for fn, v in sorted(nm.items()):
        impl = v.get('impl')
        if not impl or v.get('kind') == 'skip':
            continue
        defs = find_defs(code, impl)
        if not defs:
            rows.append({'fn': fn, 'impl': impl, 'ctx': None, 'timing': 'n/a(非定义)'})
            continue
        ctxs = set()
        for p in defs[:3]:
            name, dist = outer_ctx(code, p)
            if name:
                ctxs.add(name)
        timing = set()
        for c in ctxs:
            if c in CTX_MAP:
                timing.add(CTX_MAP[c])
            elif c in ('onDown', 'onUp', 'onMove'):
                timing.add(CTX_MAP[c])
        rows.append({'fn': fn, 'impl': impl, 'ctx': sorted(ctxs),
                     'timing': sorted(timing) if timing else ['def-top']})

    # 只报「真源 frame 但本页明显不在 frame」这类硬不匹配
    tim_old = json.load(open(TIM, encoding='utf-8')) if os.path.isfile(TIM) else {}
    want_by_fn = {r['fn']: r['want'] for r in tim_old.get('rows', [])}

    hard = []
    for r in rows:
        want = want_by_fn.get(r['fn'])
        got = r['timing'] if isinstance(r['timing'], list) else []
        if want == 'frame' and got and 'frame' not in got:
            hard.append(r)
        elif want in ('downev', 'upev', 'moveev') and got and want not in got and 'def-top' not in got:
            hard.append(r)

    with open(TIM, 'w', encoding='utf-8') as f:
        json.dump({'rows': rows, 'hard_mismatch': hard}, f, ensure_ascii=False, indent=1)

    print('=' * 92)
    print('第 2 层（收紧）：按定义位置的外层函数判定时机')
    print('=' * 92)
    print(f'  比对 {len(rows)} 条 → 硬不匹配 **{len(hard)}** 条')
    print()
    if hard:
        print('【硬不匹配（真源时机 vs 本页定义位置时机）】')
        for r in hard:
            want = want_by_fn.get(r['fn'])
            print(f'  ⊘ {r["fn"]:<26} → {r["impl"]:<20}')
            print(f'      真源: {want}   本页定义在: {r["ctx"]} → {r["timing"]}')
    else:
        print('  ✅ 无硬不匹配')
    return 0


if __name__ == '__main__':
    sys.exit(main())
