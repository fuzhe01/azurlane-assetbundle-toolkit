# S449 the 12-line context window is too permissive: ANY line within 12 lines that
# mentions `_pins` / `_pinT` / `drove.has` absorbs an unrelated write into pins-layer,
# so an injected violation near a pins block is silently classified as legitimate.
# Verified by negctl_core_whitelist.py: injected `ZZZ_TEST_S447` at L7960 was NOT
# reported (test exited 0) => the PASS had no discriminating power.
# Fix: make the semantic classification **line-local first**:
#   - if the WRITE'S OWN LINE carries the discriminating token (pin id, mouth param,
#     slider ctx...) => classify by it
#   - otherwise treat context as a weak hint ONLY when it is within 3 lines
#   - anything still unmatched => UNCLASSIFIED (must be reported)
# NOTE: no triple-quotes inside this file
import io
import re
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'

NEW_CLASSIFY = '''
def classify(ctx, line, in_pe, near_ctx=None):
    """S449 line-local first, context only as a weak 3-line hint.

    Why (verified false-green): with a 12-line context window, an injected write
    `core.setParameterValueById('ZZZ_TEST_S447', 1)` sitting 12 lines away from any
    `_pins`/`_pinT` mention was absorbed into pins-layer and never reported, so
    negctl_core_whitelist.py saw exit 0 => the PASS had no discriminating power.
    """
    near = near_ctx if near_ctx is not None else ctx
    # ① 行内就能判定的（最强）
    if in_pe and 'commit' in ctx:
        return 'paramExec-commit'
    if re.search(r"ParamMouth(Open|Form)", line):
        return 'mouth'
    if '_origSet' in line or '__l2WriteCensus' in line:
        return 'diag'
    # ② 只看**紧邻 3 行**的弱提示
    if re.search(r'\\bc2\\.|\\bcore2\\.', near):
        return 'pins-layer'
    if '_lookWrite' in near or '_lookViaPE' in near:
        return 'look-layer'
    if '_gyroVals' in near or 'eyeT' in near:
        return 'gyro-layer'
    if '_reactTw' in near:
        return 'react-layer'
    if re.search(r'l2dRevert|t\\.from|del\\s*\\[|from-to', near):
        return 'tween'
    if re.search(r'sliderMove|grab|drag', near):
        return 'slider'
    if '_pendMap' in near or '立刻写' in near:
        return 'state-now'
    if 'PhysOver' in near or 'rv-cur' in near:
        return 'physics'
    if re.search(r'for\\s*\\(.*of\\s+\\[', near) or '清零' in near:
        return 'init'
    # ③ `_pins` / `_pinT` / `drove.has` 必须在**紧邻 3 行**内才算 pin 层
    if re.search(r'_pins\\b|_pinT|drove\\.has', near):
        return 'pins-layer'
    return None
'''


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S449' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 替换 classify 整体
    si = ei = None
    for i, l in enumerate(lines):
        if l.startswith('def classify('):
            si = i
            break
    if si is None:
        print('FAIL: classify not found')
        return 1
    for k in range(si + 1, min(si + 60, len(lines))):
        if lines[k].startswith('def ') and k > si:
            ei = k - 1
            break
    if ei is None:
        ei = len(lines) - 1
    while ei > si and not lines[ei].strip():
        ei -= 1
    lines[si:ei + 1] = NEW_CLASSIFY.strip('\n').split('\n')
    print('replaced classify L%d..L%d' % (si + 1, ei + 1))

    # ② 调用点传入紧邻窗口
    for i, l in enumerate(lines):
        if 'ctx = ' in l and 'join(lines[max(0, i - 12)' in l:
            lines[i] = ("        ctx = '\\n'.join(lines[max(0, i - 12):i + 3])"
                        "           # 宽窗口只给 commit 判据用")
            lines.insert(i + 1,
                         "        near = '\\n'.join(lines[max(0, i - 3):i + 2])"
                         "   # S449 弱提示只给紧邻 3 行")
            print('added near-window')
            break
    for i, l in enumerate(lines):
        if 'key = classify(ctx, l, in_pe)' in l:
            lines[i] = 'key = classify(ctx, l, in_pe, near)'
            print('call site passes near')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())