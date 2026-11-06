# S401d fix the --all loop except indentation (try is at 12, except must be at 12)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    fixed = 0
    for i, l in enumerate(lines):
        if l.strip().startswith('except (Exception, SystemExit) as e:'):
            # 找它前面的 try，用 try 的缩进 + 0（except 与 try 同级）
            for k in range(i - 1, max(i - 6, -1), -1):
                if lines[k].strip() == 'try:':
                    ind = len(lines[k]) - len(lines[k].lstrip())
                    lines[i] = ' ' * ind + 'except (Exception, SystemExit) as e:  # noqa: BLE001'
                    fixed += 1
                    print('fixed L%d -> indent %d' % (i + 1, ind))
                    break
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('fixed %d' % fixed)
    return 0


if __name__ == '__main__':
    _sys.exit(main())