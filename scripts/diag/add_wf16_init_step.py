# S466 add step 19 (init-override end-to-end) to WF-16, so the 4-row fix is guarded.
# Also extend the blend-equivalence guard to cover BOTH modes (the auditor's correction):
#   mode=2 all start_value==0  (Additive equivalence)
#   mode=1 start_value!=0      (must be APPLIED -- this is what was missing)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

WF = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def main():
    text = io.open(WF, encoding='utf-8', newline='').read()
    if 'S466' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if '18 ' in l and 'blend' in l.lower() or ("'18 " in l and '叠加' in l):
            si = i
            break
    if si is None:
        # 退而求其次：找含 18 的步骤行
        for i, l in enumerate(lines):
            if l.strip().startswith("('18 "):
                si = i
                break
    if si is None:
        print('FAIL: cannot find step 18')
        return 1
    block = [
        '        # S466 初始化 Override 端到端：4 行 start_value（1/1/2/180）必须真的被应用',
        '        # 这是审核 §460 抓出的真缺陷（mode=1 且 start_value!=0，revert 全 -1 ⇒ 之前从未应用）',
        "        ('19 初始化 Override·start_value', ['verify_init_override.py'], False),",
    ]
    lines[si + 1:si + 1] = block
    print('inserted step 19 after L%d' % (si + 1))
    io.open(WF, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())