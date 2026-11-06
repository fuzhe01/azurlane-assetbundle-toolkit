# S409e fix indent: ob.base_url must be inside the try block (8 spaces), not 4
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    for i, l in enumerate(lines):
        if 'ob.base_url = a.url' in l and not l.startswith('        '):
            lines[i] = ' ' * 8 + l.lstrip()
            print('fixed L%d indent -> 8' % (i + 1))
            break
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    return 0


if __name__ == '__main__':
    _sys.exit(main())