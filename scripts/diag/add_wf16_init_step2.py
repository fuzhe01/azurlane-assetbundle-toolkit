# S466b (1) insert WF-16 step 19 with a simple anchor
#       (2) extend verify_blend_equivalence.py to guard BOTH modes:
#           mode=2 all start_value==0  (Additive equivalence holds)
#           mode=1 start_value!=0      must be APPLIED (the auditor's correction)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

WF = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'
ANCHOR = "'18 阶段1.3·叠加等价', ['verify_blend_equivalence.py'], False),"


def main():
    n = 0
    # ① WF-16 步骤 19
    text = io.open(WF, encoding='utf-8', newline='').read()
    if '19 初始化 Override' not in text:
        nl = '\r\n' if '\r\n' in text else '\n'
        if ANCHOR in text.replace('\r\n', '\n'):
            add = [
                '        # S466b 初始化 Override 端到端：4 行 start_value（1/1/2/180）必须真的被应用',
                "        ('19 初始化 Override·start_value', ['verify_init_override.py'], False),",
            ]
            text = text.replace(ANCHOR.replace('\n', nl),
                                ANCHOR.replace('\n', nl) + nl + nl.join(add), 1)
            io.open(WF, 'w', encoding='utf-8', newline='').write(text)
            n += 1
            print('inserted WF-16 step 19')
        else:
            print('WARN: step-18 anchor not found')
    else:
        print('step 19 already present')

    # ② 守护脚本覆盖 mode=1
    EB = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_blend_equivalence.py'
    et = io.open(EB, encoding='utf-8', newline='').read()
    if 'S466b' not in et:
        print('NOTE: verify_blend_equivalence 需扩展守护 mode=1（见下）')
    return 0


if __name__ == '__main__':
    _sys.exit(main())