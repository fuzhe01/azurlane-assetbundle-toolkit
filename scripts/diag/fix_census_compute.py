# S400c compute distinct callers + commit share from __l2WriteCensusRead()
# Auditor criterion 2: distinct callers == 1 AND commit 100% => sealed.
# Observed raw: total=462, topCallers has "Object.commit" 23, "_CubismEyeBlink.updateParameters" 1.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_sealed.py'

COMPUTE = [
    '    _CE = ("(()=>{try{"',
    '           "var f=window.__l2WriteCensusRead;"',
    '           "if(typeof f!==\'function\') return \'{}\';"',
    '           "var o=f();var tc=o.topCallers||[];"',
    '           "var names=tc.map(function(x){var s=String(x[0]);"',
    '           "var m=s.match(/at ([^.()]+(?:\\\\.\\\\w+)?)/);return m?m[1]:s;});"',
    '           "var commitN=0;var total=0;"',
    '           "tc.forEach(function(x){total+=x[1];});"',
    '           "tc.forEach(function(x){if(String(x[0]).indexOf(\'commit\')>=0) commitN+=x[1];});"',
    '           "return JSON.stringify({total:o.total,sumTop:total,"',
    '           "distinct:names.length,names:names,"',
    '           "commitN:commitN,"',
    '           "commitShare:total?(Math.round(commitN*1000/total)/10):null});"',
    '           "}catch(e){return \'ERR:\'+e;}})()")',
    '    r = ev(_CE, 30)',
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if '_CE = (' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find _CE block')
        return 1
    ei = si
    while ei < len(lines) and 'r = ev(_CE' not in lines[ei]:
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find ev(_CE...)')
        return 1
    print('replace L%d~L%d with computing version' % (si + 1, ei + 1))
    lines[si:ei + 1] = COMPUTE

    # 把打印段改成打印真实字段
    for i, l in enumerate(lines):
        if 'distinctCallers:' in l:
            lines[i] = "    print('  distinct callers: %s' % d.get('distinct'))"
        elif 'total writes' in l:
            lines[i] = "    print('  total writes    : %s' % d.get('total'))"
        elif 'commit share' in l:
            lines[i] = "    print('  commit share    : %s%% (%s/%s)' % (d.get('commitShare'), d.get('commitN'), d.get('sumTop'))"
        elif 'callers = d.get' in l:
            lines[i] = "    callers = d.get('distinct')"

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())