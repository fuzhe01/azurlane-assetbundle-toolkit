# S402b fix line 332 of build_behavior_spec.py using a placeholder-free approach
# The broken line reads:  pf = str(v.get('prefab' or '')
# The correct line is built from pieces so no quoting nightmare arises.
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'

# 用 chr() 拼出引号，彻底避开引号转义问题
Q = chr(39)          # '
ind = '        '
correct = (ind + 'pf = str(v.get(' + Q + 'prefab' + Q + ') or ' + Q + Q + ')')


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    for i, l in enumerate(lines):
        if l.strip().startswith('pf = str(v.get('):
            print('old L%d: %s' % (i + 1, l.strip()))
            lines[i] = correct
            print('new L%d: %s' % (i + 1, correct))
            break
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    return 0


if __name__ == '__main__':
    _sys.exit(main())