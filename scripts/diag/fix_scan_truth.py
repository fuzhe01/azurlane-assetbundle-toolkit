# S421c define TRUTH constant (load_circle_params referenced it but it was never defined)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'
ANCHOR = 'OUT = os.path.join(ROOT, ".diag", "costume_params.json")'
ADD = ('OUT = os.path.join(ROOT, ".diag", "costume_params.json")\n'
       '# S421c upstream truth: declares which params are genuine circle switches.\n'
       '# Those must survive the shape gates (see load_circle_params below).\n'
       'TRUTH = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")')


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'TRUTH = os.path.join' in text:
        print('already defined')
        return 0
    if ANCHOR not in text:
        print('FAIL: anchor not found')
        return 1
    text = text.replace(ANCHOR, ADD.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())