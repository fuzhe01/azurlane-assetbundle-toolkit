# S451 add the sealed-core whitelist audit as WF-16 step 16, so every regression run
# verifies 阶段2判据3 automatically (it was a standalone script nobody ran routinely).
# The audit is static (no browser) => fast, safe to put in the suite.
# Also add its negative control as a companion step 17 (must go red when injected).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'

NEW_STEPS = [
    "        # S451 阶段2「封 core」判据 3：白名单外直写点必须为 0（静态审计，不起浏览器）",
    "        ('16 封 core·白名单', ['verify_core_whitelist.py'], False),",
    "        # S451 阴性对照：向正本注入一个违规直写，审计必须判红并点名，然后还原",
    "        ('17 封 core·阴性对照', ['negctl_core_whitelist.py'], False),",
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S451' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 插在「15 心形不被固定」之后
    si = None
    for i, l in enumerate(lines):
        if "'15 心形不被固定" in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find step 15')
        return 1
    lines[si + 1:si + 1] = NEW_STEPS
    print('inserted steps 16/17 after L%d' % (si + 1))

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())