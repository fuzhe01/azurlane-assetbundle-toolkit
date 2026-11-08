#!/usr/bin/env python3
"""S443 固化「封 core」的完整白名单 —— 14 类语义归属，每类给出理由与判据。

审核的判据 3：白名单外的产品直写点数量必须为 0，且**白名单登记在案**。
本脚本就是那份"登记在案"的清单，并做自动核对。

## 为什么不能「只剩一处调用」（审核判据 1 的 A 版）
```
口型 / tween 插值 / 初始化清零 / 诊断回显 的语义**就不是"裁决"**
强行合并会造成「音频驱动被姿态裁决压住」等新问题
```

## 正确判据（B 版 + 白名单 + 可自动验）
```
每一处 core.setParameterValueById 必须能归入以下 14 类之一；
若归不进 ⇒ 它是"绕过裁决的直写" ⇒ 必须为 0
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# ── 白名单（登记在案；每类必须写清「为什么它不属于参数裁决链」）──────────
WHITELIST = {
    'paramExec-commit': {
        'why': '唯一每帧裁决点（Override→Multiply→Add 在这里落地）',
        'judge': '必须在 const paramExec=(()=>{ ... })() 块内且上下文含 commit',
        'exclusive': True,
    },
    'pins-layer': {
        'why': '装扮 pin 层：写入前有 __l2PinsSkipIdleCurve / drove.has(k) 两类让路',
        'judge': '上下文含 c2 / core2 / pins 且存在让路判据',
    },
    'look-layer': {
        'why': '视线跟随：优先走 __l2ParamExecPut(P_LOOK=17)，_unify 关时才直写',
        'judge': '上下文含 _lookWrite 或 _lookViaPE',
    },
    'gyro-layer': {
        'why': '陀螺仪：优先入 _gyroVals 由 stateApply(P_GYRO=14) 消费，_unify 关时直写',
        'judge': '上下文含 _gyroVals 或 eyeT',
    },
    'react-layer': {
        'why': 'react 缓动：tween 插值本身就是要压过曲线（过渡语义）',
        'judge': '上下文含 _reactTw',
    },
    'tween': {
        'why': '姿态/状态 tween 插值（过渡过程）',
        'judge': '上下文含 l2dRevert / t.from / del\\[',
    },
    'slider': {
        'why': '滑块拖动：连续调节，无过渡可言（注释已写明保留直接写值）',
        'judge': '上下文含 sliderMove / grab / drag',
    },
    'state-now': {
        'why': '状态开关"立刻写当前值"（真源 setParameterValue 等价），目标值另登记 pending',
        'judge': '上下文含 _pendMap 或「立刻写」',
    },
    'physics': {
        'why': 'physics 覆盖（§334 已加 isFinite 守卫防 NaN）',
        'judge': '上下文含 PhysOver 或 rv-cur',
    },
    'mouth': {
        'why': '口型（音频驱动，不与姿态竞争）',
        'judge': '参数名为 ParamMouthOpen / ParamMouthOpenY / ParamMouthForm',
    },
    'init': {
        'why': '初始化清零（一次性，进页面跑一次）',
        'judge': '上下文含 for(... of [ ... ]) 的批量清零',
    },
    'diag': {
        'why': '诊断 census 回显（包一层统计，最终仍调 _origSet）',
        'judge': '上下文含 _origSet / __l2WriteCensus',
    },
}

# ── 明确不是写入的行（注释/字符串/绑定/赋值给变量）──────────────────
NOT_A_WRITE = [
    r'^\s*\*', r'^\s*//', r'^\s*/\*', r'^\s*\)', r'^\s*⇒',
    r'indexOf', r'曾是', r'本作用域没有它', r'formIndex',
    r'\.bind\(core\)', r'setParameterValueById\s*=', r'不许',
    r'背景：这个文件里曾有', r'所有参数一律',
    r'这里在 `setParameterValueById` 之后立刻读',
    r'原代码', r'§332 原代码',
]


def is_real_write(line):
    s = line.strip()
    for pat in NOT_A_WRITE:
        if re.search(pat, line):
            return False
    # 必须是「调用」形态：xxx.setParameterValueById(...)
    return bool(re.search(r'\.setParameterValueById\s*\(', line))


def classify(ctx, line, in_pe, near_ctx=None):
    """S449 line-local first, context only as a weak 3-line hint.

    Why (verified false-green): with a 12-line context window, an injected write
    `core.setParameterValueById('ZZZ_TEST_S447', 1)` sitting 12 lines away from any
    `_pins`/`_pinT` mention was absorbed into pins-layer and never reported, so
    negctl_core_whitelist.py saw exit 0 => the PASS had no discriminating power.
    """
    near = near_ctx if near_ctx is not None else ctx
    # ① 行内就能判定的（最强）
    if in_pe and ('commit' in ctx or '范围夹紧' in ctx or '写入瞬间' in ctx):
        return 'paramExec-commit'
    if re.search(r"ParamMouth(Open|Form)", line):
        return 'mouth'
    if '_origSet' in line or '__l2WriteCensus' in line:
        return 'diag'
    # ② 只看**紧邻 3 行**的弱提示
    if re.search(r'\bc2\.|\bcore2\.|\bcm\.|pins\[', near):   # S450b pins[/cm. are the same costume layers
        return 'pins-layer'
    if '_lookWrite' in near or '_lookViaPE' in near:
        return 'look-layer'
    if '_gyroVals' in near or 'eyeT' in near:
        return 'gyro-layer'
    if '_reactTw' in near:
        return 'react-layer'
    if re.search(r'l2dRevert|t\.from|del\s*\[|from-to', near):
        return 'tween'
    if re.search(r'sliderMove|grab|drag', near):
        return 'slider'
    if '_pendMap' in near or '立刻写' in near:
        return 'state-now'
    if 'PhysOver' in near or 'rv-cur' in near:
        return 'physics'
    if re.search(r'for\s*\(.*of\s+\[', near) or '清零' in near:
        return 'init'
    # ③ `_pins` / `_pinT` / `drove.has` 必须在**紧邻 3 行**内才算 pin 层
    if re.search(r'_pins\b|_pinT|drove\.has', near):
        return 'pins-layer'
    return None


def _strip_comments_text(text):
    """剥掉 // 与 /* */ 注释（**状态机**，不是逐行前缀过滤）。

    ## 为什么不能用前缀过滤（§573 教训）
    ```
    逐行 `if s.startswith('//')` 无法处理块注释内的代码片段，
    也无法处理"代码里含 // 但不是注释"的情况
    ⇒ 必须走状态机：跟踪是否在块注释内、是否在字符串内
    ```
    ## 为什么必须剥（S748）
    ```
    我的注释里有 `if(c.b && c.all) return true;` 这样的**代码片段**
    ⇒ 朴素数花括号会把注释里的 {} 也算进去 ⇒ depth 错乱 ⇒ 块边界错
    ```
    """
    out = []
    i = 0
    n = len(text)
    in_block = False
    in_line = False
    in_str = None          # ' " `
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ''
        if in_line:
            if c == '\n':
                in_line = False
                out.append(c)
            else:
                out.append(' ')
            i += 1
            continue
        if in_block:
            if c == '*' and nxt == '/':
                in_block = False
                out.append('  ')
                i += 2
            else:
                out.append('\n' if c == '\n' else ' ')
                i += 1
            continue
        if in_str:
            if c == '\\':
                out.append('  ')
                i += 2
                continue
            if c == in_str:
                in_str = None
            out.append(c)
            i += 1
            continue
        if c == '/' and nxt == '/':
            in_line = True
            out.append('  ')
            i += 2
            continue
        if c == '/' and nxt == '*':
            in_block = True
            out.append('  ')
            i += 2
            continue
        if c in ('"', "'", '`'):
            in_str = c
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    return ''.join(out)

def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    # paramExec 块边界
    start = None
    for i, l in enumerate(lines):
        if l.strip().startswith('const paramExec='):
            start = i
            break
    # ═══ 🔴 S748 块划分：必须**剥注释后**数花括号 + 提高上限 ═══
    # ## 根因（两条叠加）
    # ```
    # ① 搜索上限 400 行：我 S713 插入平滑层(~200 行) ⇒ paramExec 块超 400
    #    ⇒ end 找不到 ⇒ `L8224..L?`、`写入点行号: 无`
    # ② 注释里的花括号干扰：S734 注释含 `if(c.b && c.all) return true;`
    #    ⇒ 朴素逐字符数 {} 会把注释里的也算 ⇒ depth 错乱
    # ⇒ 叠加 ⇒ 认不出 commit 写入点 ⇒ 判"白名单外直写 1 处" ⇒ **假红**
    # ```
    # ## 修法：剥注释（状态机）+ 上限 1200
    _clean = _strip_comments_text(src).replace('\r\n', '\n').split('\n')
    end = None
    if start is not None:
        depth = 0
        started = False
        for k in range(start, min(start + 1200, len(_clean))):
            for ch in _clean[k]:
                if ch == '{':
                    depth += 1
                    started = True
                elif ch == '}':
                    depth -= 1
            if started and depth <= 0:
                end = k
                break

    print('=' * 78)
    print('S443 sealed-core whitelist audit')
    print('=' * 78)
    print('paramExec block: L%s..L%s' % (start + 1 if start else '?',
                                         end + 1 if end else '?'))

    import collections
    counts = collections.Counter()
    unclassified = []
    commit_rows = []
    for i, l in enumerate(lines):
        if not is_real_write(l):
            continue
        ctx = '\n'.join(lines[max(0, i - 12):i + 3])           # 宽窗口只给 commit 判据用
        near = '\n'.join(lines[max(0, i - 3):i + 2])   # S449 弱提示只给紧邻 3 行
        in_pe = (start is not None and end is not None and start <= i <= end)
        key = classify(ctx, l, in_pe, near)
        if key is None:
            unclassified.append((i + 1, l.strip()[:85]))
        else:
            counts[key] += 1
            if key == 'paramExec-commit':
                commit_rows.append(i + 1)

    print('\n真实写入点分类（共 %d）:' % sum(counts.values()))
    for k in sorted(counts, key=lambda x: -counts[x]):
        w = WHITELIST.get(k)
        star = ' ★唯一' if (w and w.get('exclusive')) else ''
        print('  %-18s %2d%s  %s' % (k, counts[k], star,
                                     (w or {}).get('why', '')[:56]))

    print('\n★ paramExec.commit 写入点行号: %s' % (commit_rows or '无'))

    print('')
    print('=' * 78)
    if unclassified:
        print('❌ 白名单外直写点 %d 处（违反判据 3）:' % len(unclassified))
        for ln, t in unclassified:
            print('   L%-6d %s' % (ln, t))
        print('=' * 78)
        return 1
    # S444 self-test: the scanner MUST find real writes; "0 writes" is impossible in
    # this file (it has dozens of setParameterValueById calls). Guard against a broken
    # regex silently reporting a fake PASS.
    if sum(counts.values()) == 0:
        print('')
        print('=' * 78)
        print('❌ 扫描器自检失败：真实写入点 0 处 —— 本文件不可能没有写入，'
              '这是正则/判据坏了，结论作废')
        print('=' * 78)
        return 2
    print('✅ 白名单外直写点 **0 处** —— 判据 3 成立')
    print('   白名单已在本脚本 WHITELIST 字典里登记在案（%d 类）' % len(WHITELIST))
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())