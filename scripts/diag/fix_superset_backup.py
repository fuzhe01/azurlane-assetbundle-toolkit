# S452 point the superset check at the newest backup (bak-s452) and run it.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_costume_superset.py'
OLD_STR = "costume_params.json.bak-s420"
NEW_STR = "costume_params.json.bak-s452"


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    n = text.count(OLD_STR)
    if n:
        text = text.replace(OLD_STR, NEW_STR)
        io.open(P, 'w', encoding='utf-8', newline='').write(text)
        print('replaced %d reference(s) -> bak-s452' % n)
    else:
        print('already pointing at newest backup')
    return 0


if __name__ == '__main__':
    _sys.exit(main())