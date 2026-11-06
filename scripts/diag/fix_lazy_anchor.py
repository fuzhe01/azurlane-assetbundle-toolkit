# S433b fix the anchor: renderLive2D is declared as `async function renderLive2D(s, sk)`
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\fix_curve_lazy_hook.py'
OLD = "ANCHOR = '" + 'function renderLive2D(' + "'"
NEW = "ANCHOR = '" + 'async function renderLive2D(' + "'"


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if OLD in text:
        text = text.replace(OLD, NEW, 1)
        io.open(P, 'w', encoding='utf-8', newline='').write(text)
        print('anchor updated to async form')
        return 0
    if NEW in text:
        print('already async')
        return 0
    print('FAIL: anchor line not found')
    return 1


if __name__ == '__main__':
    _sys.exit(main())