# S400b fix the census read expression (real export is __l2WriteCensusRead())
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_sealed.py'

NEW = [
    '    _CE = ("(()=>{try{"',
    '           "var f=window.__l2WriteCensusRead;"',
    '           "if(typeof f!==\'function\') return \'{}\';"',
    '           "return JSON.stringify(f());"',
    '           "}catch(e){return \'ERR\';}})()")',
    '    r = ev(_CE, 30)',
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    si = None
    for i, l in enumerate(lines):
        if '__l2Census' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find census line')
        return 1
    print('replace L%d~L%d' % (si + 1, si + 2))
    lines[si:si + 2] = NEW
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())