# S418c rewrite the three broken JS calls: the `% PID` was applied only to the LAST
# concatenated fragment (because of implicit string concatenation), producing broken JS.
# Build full expressions with explicit .format-free concatenation.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\probe_costume_by_id.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    def find_block(start_marker, end_pred):
        si = None
        for i, l in enumerate(lines):
            if start_marker in l:
                si = i
                break
        if si is None:
            return None, None
        ei = si
        while ei < len(lines) and not end_pred(lines[ei]):
            ei += 1
        return si, ei

    # 读值的 JS（用于 [2] 与 [4]）
    read_js = ('    _JS_READ = ("(()=>{try{var c=window.__l2CoreRef();"')
    read_js2 = ('                + "var ix=c.getParameterIndex(' + Q + ' + PID + ' + Q + ');"')
    read_js3 = ('                + "var raw=c._model.parameters.values;"')
    read_js4 = ('                + "return JSON.stringify({ix:ix,"
                "v:ix>=0?+raw[ix].toFixed(4):null});"')
    read_js5 = ('                + "}catch(e){return ' + Q + 'ERR' + Q + ';}})()")')

    # ① [2] BEFORE
    si, ei = find_block('[2] parameter value BEFORE', lambda l: 'PID, 25))' in l)
    if si is None:
        print('FAIL: cannot find [2]')
        return 1
    print('rewrite [2] L%d~L%d' % (si + 1, ei + 1))
    lines[si:ei + 1] = [
        '    _JS_READ = ("(()=>{try{var c=window.__l2CoreRef();"',
        '                + "var ix=c.getParameterIndex(" + _qk(P) + PID + _qk(P) + ");"',
        '                + "var raw=c._model.parameters.values;"',
        '                + "return JSON.stringify({ix:ix,'
        'v:ix>=0?+raw[ix].toFixed(4):null});"',
        '                + "}catch(e){return " + _qk(P) + "ERR" + _qk(P) + ";}})()")',
        "    print('\\n[2] parameter value BEFORE')",
        "    print(' ', ev(_JS_READ, 25))",
    ]

    # ② [3] call
    si, ei = find_block('[3] call __l2CostumeById', lambda l: 'PID, 30))' in l)
    if si is not None:
        print('rewrite [3] L%d~L%d' % (si + 1, ei + 1))
        lines[si:ei + 1] = [
            "    print('\\n[3] call __l2CostumeById(%r)' % PID)",
            '    _JS_CALL = ("(()=>{try{var f=window.__l2CostumeById;"',
            '                 + "if(typeof f!==' + _qk(P) + 'function' + _qk(P) + ')'
            ' return ' + _qk(P) + 'no-export' + _qk(P) + ';"',
            '                 + "var r=f(" + _qk(P) + ' + PID + ' + _qk(P) + ');"',
            '                 + "return JSON.stringify(r);"',
            '                 + "}catch(e){return ' + _qk(P) + 'ERR' + _qk(P) + ';}})()")',
            "    print(' ', ev(_JS_CALL, 30))",
            '    time.sleep(1.5)',
        ]

    # ③ [4] AFTER
    si, ei = find_block('[4] parameter value AFTER', lambda l: 'PID, 25))' in l)
    if si is not None:
        print('rewrite [4] L%d~L%d' % (si + 1, ei + 1))
        lines[si:ei + 1] = [
            "    print('\\n[4] parameter value AFTER')",
            "    print(' ', ev(_JS_READ, 25))",
        ]

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


def _qk(prefix):
    return 'chr(39)'


if __name__ == '__main__':
    _sys.exit(main())