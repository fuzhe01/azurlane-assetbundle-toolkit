# S405b fix the truncated _negctl_why line and drop the stale old _negctl text
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if "n['_negctl_why']" in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find _negctl_why')
        return 1
    ei = si
    while ei < len(lines) and 'c[' + Q + 'input' + Q + '][\'start_value\']))' not in lines[ei]:
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find old _negctl end')
        return 1
    print('rewrite L%d~L%d' % (si + 1, ei + 1))
    new = [
        "        n['_negctl_why'] = ("
        "'truth=%s, no-op/baseline=%s, control expects %s (all three distinct)'"
        " % (_tv, _nope, _odd))",
    ]
    lines[si:ei + 1] = new
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())