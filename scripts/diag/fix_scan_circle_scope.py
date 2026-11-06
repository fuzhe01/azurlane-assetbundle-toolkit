# S421e make the circle cache module-level so classify() can see it
# (previously `_CIRCLE` was a local inside ranges_of; classify referenced it => NameError)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 删掉 ranges_of 里的局部 _CIRCLE
    out = []
    for l in lines:
        if l.strip() == '_CIRCLE = _CIRCLE_PARAMS_CACHE':
            print('removed local _CIRCLE line')
            continue
        out.append(l)
    lines = out

    # ② classify 里改用模块级 _CIRCLE_PARAMS_CACHE
    for i, l in enumerate(lines):
        if l.strip().startswith('if name in _CIRCLE:'):
            lines[i] = l.replace('_CIRCLE', '_CIRCLE_PARAMS_CACHE')
            print('classify uses module-level cache')
            break
    for i, l in enumerate(lines):
        if '_sv, _tv = _CIRCLE.get(' in l:
            lines[i] = l.replace('_CIRCLE', '_CIRCLE_PARAMS_CACHE')
            break

    # ③ ranges_of 里改用模块级
    for i, l in enumerate(lines):
        if 'pid not in _CIRCLE)' in l:
            lines[i] = l.replace('_CIRCLE', '_CIRCLE_PARAMS_CACHE')
            print('ranges_of uses module-level cache')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())