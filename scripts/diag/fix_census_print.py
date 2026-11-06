# S400f replace the malformed commit-share print with a clean version
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_sealed.py'

CLEAN = [
    "    _cs = d.get('commitShare')",
    "    _cn = d.get('commitN')",
    "    _st = d.get('sumTop')",
    "    print('  commit share    : {}% ({}/{})'.format(_cs, _cn, _st))",
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    si = None
    for i, l in enumerate(lines):
        if l.startswith('    print(') and 'commit share' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find commit share print')
        return 1
    print('replace L%d' % (si + 1))
    lines[si:si + 1] = CLEAN
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())