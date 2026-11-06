# S400d delete the stray print line accidentally written into line 2 (inside docstring)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_sealed.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    removed = 0
    i = 0
    while i < min(len(lines), 12):
        l = lines[i]
        if l.startswith('    print(') and 'commit share' in l:
            print('remove stray L%d: %s' % (i + 1, l[:80]))
            del lines[i]
            removed += 1
            continue
        i += 1
    if not removed:
        print('nothing removed')
        return 0
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK removed %d' % removed)
    return 0


if __name__ == '__main__':
    _sys.exit(main())