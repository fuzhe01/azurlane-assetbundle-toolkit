#!/usr/bin/env python3
"""静态清单：所有 `paramExec.put` 写入点 → 它的「下一帧谁重申」来源。

## 为什么需要（2026-11-14，一天内 3 个同类缺陷）
`paramExec.cells` 每帧 `commit` 后清空。任何写入点都必须能回答：
```
下一帧谁重申这个值？若答案不是「常驻状态/表」⇒ 必然静默回落
```

## 输出
每个 `paramExec.put(` 调用点一行：文件行号 / 所在函数 / 表达式 / 上下文关键词。
标出「疑似无常驻驱动源」的（靠关键词判断，需要人工复核）。

## 这是**审查清单**，不是判据
关键词判断会有误报/漏报，但能保证「每个写入点都被看过一遍」——
这正是缺失的那一步：三次缺陷都不是「判据写错」，而是「根本没检查这个点」。
"""
import io
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

# 有常驻驱动源的关键词（出现即认为「有人每帧重申」）
DRIVEN = {
    'STOGS': 'STOGS 条目（P_STATE/P_SMOOTH/P_COSTUME，每帧遍历）',
    '_initOvHold': '_initOvHold（每帧重申表）',
    '__l2DragTarget': '__l2DragTarget（独立遍历，每帧消费）',
    'st.vx': 'relation 常驻状态 st.vx/st.vy（每帧写）',
    'st.vy': 'relation 常驻状态',
    't._tw': 'STOGS tween（t._tw，每帧推进）',
    '_smoothTw': '_smoothTw（tween，到期后**必须交接**否则回落）',
    '__l2RevertTween': '回弹 tween（每帧推进，到期删除前已到位）',
    'pv': '参数面板滑块（点击/拖动即时写，独立机制）',
}

SUSPECT_TW = '_smoothTw'


def main():
    s = io.open(HTML, encoding='utf-8', errors='replace').read()
    lines = s.split('\n')

    # 找所有 paramExec.put( 调用
    calls = []
    for i, l in enumerate(lines):
        if 'paramExec.put(' not in l:
            continue
        if 'const put=' in l or 'put:(pid' in l:
            continue                                  # 定义处
        # 收集该调用（可能跨行）
        j = i
        buf = l
        depth = l.count('(') - l.count(')')
        while depth > 0 and j + 1 < len(lines) and (j - i) < 8:
            j += 1
            buf += ' ' + lines[j].strip()
            depth += lines[j].count('(') - lines[j].count(')')
        expr = re.search(r'paramExec\.put\(([^;]*)\)', buf)
        calls.append((i + 1, buf.strip(), expr.group(1) if expr else '?'))

    print('=== `paramExec.put` 调用点清单（共 %d）===' % len(calls))
    print()

    # ── 判定「每帧」还是「一次性」——这是清单的核心区分
    #    每帧函数内 ⇒ 它自己就是驱动源（不需要额外重申）
    #    事件回调内 ⇒ 一次性写 ⇒ **必须**有常驻驱动源，否则下一帧回落
    def _fn_ranges(src_lines):
        """找关键函数的行号区间（粗略按大括号配对）。"""
        ranges = {}
        for name in ('stateApply', '_tickDownTarget', 'onUp', 'onDown', 'onMove',
                     'fireTrigger', 'fireClickMany', 'firePartStep', 'splitMove',
                     'relMove', 'relRelease', 'sendLook', 'applyLook'):
            for i, l in enumerate(src_lines):
                if re.search(r'(const|function)\s+' + name + r'\s*[=(]', l):
                    depth = 0; started = False; end = i
                    for j in range(i, min(len(src_lines), i + 900)):
                        depth += src_lines[j].count('{') - src_lines[j].count('}')
                        if '{' in src_lines[j]: started = True
                        if started and depth <= 0:
                            end = j; break
                    ranges[name] = (i + 1, end + 1)
                    break
        return ranges

    ranges = _fn_ranges(lines)

    def _where(ln):
        for nm, (a, b) in ranges.items():
            if a <= ln <= b:
                return nm
        return None

    suspect = []
    for ln, buf, expr in calls:
        # 往上 40 行找驱动源关键词
        lo = max(0, ln - 41)
        ctx = '\n'.join(lines[lo:ln])
        hits = [k for k in DRIVEN if k in ctx or k in buf]
        tag = hits[0] if hits else None
        why = DRIVEN.get(tag, '') if tag else ''
        # 特判：_smoothTw 建立的 tween 本身不是驱动源，要看是否有交接
        if tag == SUSPECT_TW:
            has_handoff = ('__l2DragTarget' in '\n'.join(lines[ln - 1:ln + 12]))
            why = (why + ' ⇒ 有交接 ✅') if has_handoff else (why + ' ⇒ **无交接 ❌**')
            if not has_handoff:
                suspect.append((ln, expr, '_smoothTw 无交接'))
        fn = _where(ln)
        per_frame = (fn == 'stateApply')
        if per_frame:
            verdict = '每帧（在 stateApply 内，自身即驱动源）✅'
        elif tag:
            verdict = why
        else:
            verdict = '⚠️ **一次性写 + 未见常驻驱动源**'
            suspect.append((ln, expr, 'fn=%s' % (fn or '?')))
        print('  L%-6d %-40s %-14s %s' % (ln, expr[:40], (fn or '-'), verdict))

    print()
    print('=' * 74)
    print('  无驱动源 / 无交接的点: %d' % len(suspect))
    for ln, expr, why in suspect:
        print('    L%-6d %-40s %s' % (ln, expr[:40], why))
    print()
    print('  ★ 这份清单不是判据，是**审查清单**。')
    print('    每个「⚠️」点都必须人工回答：下一帧谁重申它？')
    print('    答不出 ⇒ 就是同类缺陷（写进 cells 却没人接管）。')
    return 0


if __name__ == '__main__':
    sys.exit(main())