# S401c fix the over-indented except in crosscheck (should be 4 spaces, not 8)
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
        if l == '        except Exception as e:  # noqa: BLE001':
            # 只有当前面是 try: 且该 try 缩进 4 时才需要改
            if i > 0 and lines[i - 2:i].count('    try:') > 0 or (i > 1 and lines[i - 2] == '    try:'):
                lines[i] = '    except Exception as e:  # noqa: BLE001'
                fixed += 1
                print('fixed L%d (dedent to 4)' % (i + 1))
    # 更稳的判据：找 `    try:` 后紧跟的 `        except`
    for i, l in enumerate(lines):
        if l == '    try:' and i + 2 < len(lines) and lines[i + 2].startswith('        except'):
            lines[i + 2] = '    except Exception as e:  # noqa: BLE001'
            fixed += 1
            print('fixed L%d via try-pair' % (i + 3))
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('fixed %d' % fixed)
    return 0


if __name__ == '__main__':
    _sys.exit(main())