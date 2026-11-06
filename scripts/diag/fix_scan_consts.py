# S453b define OLD_TABLE / MOC3 constants used by _load_carryover (they were referenced
# but never declared, so importing the module failed with NameError).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_costume_by_range.py'

ANCHOR = 'CARRYOVER = _load_carryover()'
DEFS = [
    '# S453b paths used by the carry-over whitelist',
    'OLD_TABLE = os.path.join(ROOT, "Output", "gallery_v2", "costume_params.json.bak-s452")',
    'MOC3 = os.path.join(ROOT, "Output", "gallery_v2", "moc3_params.json")',
    '',
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S453b' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if ANCHOR not in text:
        print('FAIL: CARRYOVER anchor not found')
        return 1
    text = text.replace(ANCHOR, '\n'.join(DEFS).replace('\n', nl) + ANCHOR, 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK defined OLD_TABLE / MOC3')
    return 0


if __name__ == '__main__':
    _sys.exit(main())