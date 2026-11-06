# S450b replace the near-window pins rule by line number, building the pattern with chr()
# so no shell quoting is involved.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'
BS = chr(92)   # backslash


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 目标模式：\bc2\. | \bcore2\. | \bcm\. | pins\[
    pat = BS + 'bc2' + BS + '.|' + BS + 'bcore2' + BS + '.|' + BS + 'bcm' + BS + '.|pins' + BS + '['
    newline = ("    if re.search(r'" + pat + "', near):"
               "   # S450b pins[/cm. are the same costume layers")

    for i, l in enumerate(lines):
        if 'bc2' in l and 're.search' in l:
            print('old L%d: %s' % (i + 1, l.strip()[:100]))
            lines[i] = newline
            print('new L%d: %s' % (i + 1, newline.strip()[:100]))
            io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
            print('OK')
            return 0
    print('FAIL: anchor not found')
    return 1


if __name__ == '__main__':
    _sys.exit(main())