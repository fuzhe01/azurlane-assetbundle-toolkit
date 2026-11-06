# S421b call _init_circle() at main start (it was defined but never invoked, so the
# circle cache stayed empty and the shape-gate exemption never fired).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_init_circle()' in text and text.count('_init_circle()') >= 2:
        print('already called')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    for i, l in enumerate(lines):
        if l.strip() == 'def main():':
            lines.insert(i + 1, '    _init_circle()   # S421b warm the circle cache')
            print('inserted call at L%d' % (i + 2))
            break
    else:
        print('FAIL: cannot find def main()')
        return 1
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())