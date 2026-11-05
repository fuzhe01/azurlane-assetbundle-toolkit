#!/usr/bin/env python3
"""第 2 层：**调用时机比对** —— 真源函数由谁在什么时机调用，本页 impl 是否同一时机。

## 为什么单看「函数存在」不够
真源的机制语义常常取决于**调用者**：
```
`updateRelationValue` 每帧由 `stepParameter` 调     ⇒ 本页若只在点击时跑就错
`checkReset`        每帧由 `stepParameter` 调       ⇒ 同上
`onPointDown`       由 Unity EventTrigger 的按下事件 ⇒ 本页必须挂 pointerdown
`checkResetTriggerTime` 由 `stopDrag`（松手）调     ⇒ 必须挂 onUp
```
## 判据
```
① 找真源调用者：在该文件里 grep `${fn}(` 的调用点，向上找函数定义
② 归类时机：
   frame     由 stepParameter / update / LateUpdate 每帧调
   downev    由 onPointDown/startDrag 调
   upev      由 onPointUp/stopDrag 调
   moveev    由 onPointDrag/updateDrag 调
   click     由 updateTrigger 的 DRAG_CLICK 分支调
   load      由 GenerateData/Start/Awake 调（装载期）
   other     其它
③ 本页 impl 的所在时机：看它在哪个上下文附近（addEventListener / ticker.add /
   beforeModelUpdate / onDown / onUp / onMove / stateApply / fireTrigger / 定义处）
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
JS = ROOT + r'\gallery_src\index.html'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
OUT = ROOT + r'\docs\spec\l2d_map_timing.json'

# 时机 → 本页对应的上下文关键词
JS_CTX = {
    'frame': ['ticker.add', 'beforeModelUpdate', 'stateApply', '@frame'],
    'downev': ['pointerdown', 'onDown'],
    'upev': ['pointerup', 'onUp'],
    'moveev': ['pointermove', 'onMove'],
    'click': ['fireTrigger', 'onUp'],
    'load': ['loadShipL2dMap', 'init', 'await'],
}

FRAME_CALLERS = {'stepParameter', 'updateStep', 'LateUpdate', 'Update'}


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


def build_lua_index():
    """(file, line) → 所在函数名"""
    idx = {}
    for f in os.listdir(LUA):
        if not (f.startswith('live2d') or f == 'l2dboundsui.lua'):
            continue
        p = os.path.join(LUA, f)
        if not os.path.isfile(p):
            continue
        lines = open(p, encoding='utf-8', errors='ignore').read().split('\n')
        cur = None
        depth = 0
        for i, l in enumerate(lines):
            m = re.search(r'slot0\.(\w+)\s*=\s*function', l)
            if m:
                cur = m.group(1)
                depth = 0
            if cur:
                idx[(f, i + 1)] = cur
                depth += len(re.findall(r'\bfunction\b', l)) - len(re.findall(r'\bend\b', l))
                if depth <= 0 and i > 0 and re.match(r'\s*end\s*$', l):
                    cur = None
    return idx


def lua_callers(fn, lua_idx):
    """返回调用 fn 的上层函数集合（跨文件）"""
    callers = set()
    pat = re.compile(r'[:.]?' + re.escape(fn) + r'\s*\(')
    for f in os.listdir(LUA):
        if not (f.startswith('live2d') or f == 'l2dboundsui.lua'):
            continue
        p = os.path.join(LUA, f)
        if not os.path.isfile(p):
            continue
        lines = open(p, encoding='utf-8', errors='ignore').read().split('\n')
        for i, l in enumerate(lines):
            if pat.search(l) and ('slot0.' + fn + ' =' not in l) and ('function' not in l.split(fn)[0][-20:]):
                c = lua_idx.get((f, i + 1))
                if c and c != fn:
                    callers.add(c)
    return callers


def classify_timing(callers):
    if not callers:
        return 'unknown', []
    for c in callers:
        if c in FRAME_CALLERS:
            return 'frame', list(callers)
    for c, t in (('onPointDown', 'downev'), ('startDrag', 'downev'),
                 ('onPointUp', 'upev'), ('stopDrag', 'upev'),
                 ('onPointDrag', 'moveev'), ('updateDrag', 'moveev'),
                 ('updateTrigger', 'click'),
                 ('GenerateData', 'load'), ('Ctor', 'load')):
        if c in callers:
            return t, list(callers)
    return 'other', list(callers)


def js_contexts(impl, code):
    """impl 在代码里出现的上下文归类"""
    ctxs = set()
    for m in re.finditer(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code):
        a, b = max(0, m.start() - 900), min(len(code), m.end() + 900)
        win = code[a:b]
        for t, kws in JS_CTX.items():
            if any(k in win for k in kws):
                ctxs.add(t)
    return ctxs


def main():
    code = strip_comments(open(JS, encoding='utf-8').read())
    nm = json.load(open(NM, encoding='utf-8'))
    lua_idx = build_lua_index()

    rows = []
    for fn, v in sorted(nm.items()):
        impl = v.get('impl')
        if not impl or v.get('kind') == 'skip':
            continue
        callers = lua_callers(fn, lua_idx)
        want, cl = classify_timing(callers)
        got = js_contexts(impl, code)
        match = (want == 'unknown' or want in got
                 or (want == 'click' and 'upev' in got)
                 or (want == 'frame' and 'frame' in got))
        rows.append({'fn': fn, 'impl': impl, 'want': want,
                     'callers': cl[:3], 'got': sorted(got), 'match': match})

    bad = [r for r in rows if not r['match'] and r['want'] != 'unknown']
    unk = [r for r in rows if r['want'] == 'unknown']

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'rows': rows, 'mismatch': bad, 'unknown': unk},
                  f, ensure_ascii=False, indent=1)

    print('=' * 92)
    print('第 2 层：调用时机比对')
    print('=' * 92)
    print(f'  比对 {len(rows)} 条')
    print(f'  时机不匹配: **{len(bad)}** 条')
    print(f'  真源调用者未知（无上层调用点）: {len(unk)} 条')
    print()
    if bad:
        print('【时机不匹配清单】')
        for r in bad:
            print(f'  ⊘ {r["fn"]:<26} → {r["impl"]:<20}')
            print(f'      真源时机: {r["want"]}（调用者 {r["callers"]}）')
            print(f'      本页时机: {r["got"]}')
        print()
    print(f'  产物: {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
