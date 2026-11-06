# S400e add the missing closing paren on the commit-share print line
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_sealed.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    for i, l in enumerate(lines):
        if l.startswith('    print(') and 'commit share' in l:
            if not l.rstrip().endswith(')'):
                lines[i] = l.rstrip() + ')'
                print('fixed L%d (added closing paren)' % (i + 1))
            break
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    return 0


if __name__ == '__main__':
    _sys.exit(main())