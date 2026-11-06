# S397 fix import order: move cdp_wait import after the stdlib imports
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    ins = None
    cw = None
    for i, l in enumerate(lines):
        if l.startswith('sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))'):
            ins = i
        if l.strip() == 'import cdp_wait':
            cw = i
    if ins is None or cw is None:
        print('FAIL: cannot locate sys.path.insert / import cdp_wait')
        return 1
    if cw < ins:
        print('FAIL: cdp_wait already after sys.path.insert')
        return 0

    # 摘掉旧的 cdp_wait 行与其上方的 sys.path.insert 行，重新放到 import 段之后
    del lines[cw]
    del lines[ins]
    # 重新定位最后一个 import 行
    last = 0
    for i, l in enumerate(lines):
        if l.startswith('import ') and i < 40:
            last = i
    lines[last + 1:last + 1] = [
        'sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))',
        'import cdp_wait',
    ]
    print('moved sys.path.insert + import cdp_wait to after line %d' % (last + 1))

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())