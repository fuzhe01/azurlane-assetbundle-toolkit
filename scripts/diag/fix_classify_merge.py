# S407f collapse the two-line note into one line (the % operator was split across lines)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\classify_spec_failures.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if 'note = (' in l and 'circle target=' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find note line')
        return 1
    ei = si
    while ei < len(lines) and 'tr.get(' in lines[ei]:
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find continuation')
        return 1
    print('collapse L%d~L%d' % (si + 1, ei + 1))
    merged = ("                note = ("
              + Q + '真源有 circle target=%s，产品 toggle 返回 %s => 真缺陷'
              + Q + ' % (at.get(' + Q + 'target' + Q + '), tr.get(' + Q + 'err' + Q + ')))')
    lines[si:ei + 1] = [merged]
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())