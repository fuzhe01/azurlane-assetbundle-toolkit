# S404b rewrite the models comprehension line cleanly (no quote juggling)
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\dump_spec_multi.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找到 comprehension 的三行起止
    si = None
    for i, l in enumerate(lines):
        if 'models = sorted(' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find models comprehension')
        return 1
    ei = si
    while ei < len(lines) and 'L2D_DIR' not in lines[ei]:
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find L2D_DIR in comprehension')
        return 1
    print('rewrite L%d~L%d' % (si + 1, ei + 1))
    new = [
        '    _tpl = B.load(B.SKIN_TPL)',
        '    _pref = set()',
        '    for _v in _tpl.values():',
        '        if isinstance(_v, dict):',
        '            _p = str(_v.get(' + Q + 'prefab' + Q + ') or ' + Q + Q + ')',
        '            if _p and os.path.isdir(os.path.join(B.L2D_DIR, _p)):',
        '                _pref.add(_p)',
        '    models = sorted(_pref)',
    ]
    lines[si:ei + 1] = new
    # 原先下面还有一行打印，保持
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())