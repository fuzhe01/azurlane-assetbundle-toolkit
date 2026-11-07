# S458b add step 18 (stage-1.3 blend equivalence guard) to WF-16
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S458' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if '17 ' in l and 'core' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find step 17')
        return 1
    block = [
        '        # S458 阶段1.3：Additive/Multiply 等价性守护',
        '        # 数据事实：mode=2 共 195 行、start_value 全部为 0 ⇒ Add 与 Override 逐位相同',
        '        # 一旦数据出现非 0 start_value，本步骤立刻报失效 ⇒ 那时必须真正执行叠加',
        "        ('18 阶段1.3·叠加等价', ['verify_blend_equivalence.py'], False),",
    ]
    lines[si + 1:si + 1] = block
    print('inserted step 18 after L%d' % (si + 1))
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())