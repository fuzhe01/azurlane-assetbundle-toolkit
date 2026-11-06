# S402 skin_chain: add casefold fallback (35 models have no exact prefab match, 9 are
# recoverable by casefold - e.g. Roman-numeral case variants like Z46_2 / lafeiii_3).
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'

OLD = [
    'def skin_chain(model, tpl, tpl_lines):',
    '    # prefab field is the model directory name - the only stable key->skin link.',
    '    for sid, v in tpl.items():',
    '        if not isinstance(v, dict):',
    '            continue',
    '        if str(v.get(' + "'prefab'" + ' or ' + "''" + ') == model:',
    '            ids = v.get(' + "'ship_l2d_id'" + ')',
    '            if isinstance(ids, list) and ids:',
    '                return sid, [str(x) for x in ids], v',
]
NEW = [
    'def skin_chain(model, tpl, tpl_lines):',
    '    # prefab field is the model directory name - the only stable key->skin link.',
    '    #',
    '    # S402 casefold fallback: 35 of 264 Live2D dirs have NO exact prefab match in',
    '    # ship_skin_template.json. 9 of them are recoverable by casefolding (Roman-',
    '    # numeral case variants: Z46_2 vs z46_2, lafeiii_3 vs lafeiIII_3, etc).',
    '    # The remaining 26 genuinely have no template entry (config lag), and keep',
    '    # raising SystemExit so they are counted as build failures, not silently skipped.',
    '    exact = None',
    '    folded = None',
    '    ml = model.lower()',
    '    for sid, v in tpl.items():',
    '        if not isinstance(v, dict):',
    '            continue',
    '        pf = str(v.get(' + "'prefab'" + ' or ' + "''" + ')',
    '        if not pf:',
    '            continue',
    '        ids = v.get(' + "'ship_l2d_id'" + ')',
    '        if not (isinstance(ids, list) and ids):',
    '            continue',
    '        if pf == model:',
    '            exact = (sid, [str(x) for x in ids], v)',
    '            break',
    '        if folded is None and pf.lower() == ml:',
    '            folded = (sid, [str(x) for x in ids], v)',
    '    if exact:',
    '        return exact',
    '    if folded:',
    '        return folded',
    '    raise SystemExit(' + "'ship_skin_template has no prefab == %r (not even casefolded)'" + ' % model)',
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.startswith('def skin_chain('):
            si = i
            break
    if si is None:
        print('FAIL: cannot find skin_chain')
        return 1
    ei = None
    for k in range(si, min(si + 20, len(lines))):
        if 'ship_skin_template' in lines[k] and 'raise SystemExit' in lines[k] or \
           (lines[k].strip().startswith('raise SystemExit') and 'prefab' in lines[k]):
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find skin_chain end')
        return 1
    print('replace skin_chain L%d~L%d' % (si + 1, ei + 1))
    lines[si:ei + 1] = NEW
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())