# S405 fix NEGCTL-CIRCLE: its expectation equalled the baseline, so it landed in
# CONFOUNDED instead of FAIL => the judge had no discriminating power => pass rate void.
# The file's own comment (L538) states the rule: a negative control must pick a value
# that differs from truth AND from the idle/no-op value AND from the curve value.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'

OLD = [
    "        n['input'] = dict(n['input'], pre_state=float(n['input']['start_value']))",
    "        n['expect'] = dict(n['expect'], value=float(n['input']['start_value']))",
]
NEW = [
    "        # S405 a negative control must NOT use a value the baseline can also read.",
    "        # The previous version set expect = start_value AND pre_state = start_value,",
    "        # so 'observed == expect' AND 'baseline == expect' both held => the verdict",
    "        # was CONFOUNDED, not FAIL => the judge had no discriminating power.",
    "        # Rule (already stated at L538): pick a value different from truth, from the",
    "        # no-op value, and from the idle curve value. Here: truth = target, no-op =",
    "        # start_value, so use a third distinct number derived from both.",
    "        _sv = float(n['input']['start_value'])",
    "        _tv = float(n['input']['target'])",
    "        _nope = _sv if abs(_sv) > TOL else 0.0",
    "        _odd = _tv + (_tv - _nope if abs(_tv - _nope) > TOL else 3.5)",
    "        if abs(_odd - _tv) <= TOL:",
    "            _odd = _tv + 3.5",
    "        if abs(_odd - _nope) <= TOL:",
    "            _odd = _nope - 3.5",
    "        n['input'] = dict(n['input'], pre_state=_nope)",
    "        n['expect'] = dict(n['expect'], value=_odd)",
    "        n['_negctl_why'] = ('truth=%s, no-op/baseline=%s, control expects %s"
    " (all three distinct)' % (_tv, _nope, _odd))",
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
        if "n['input'] = dict(n['input'], pre_state=float(n['input']['start_value']))" in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find NEGCTL-CIRCLE lines')
        return 1
    print('replace L%d~L%d' % (si + 1, si + 2))
    lines[si:si + 2] = NEW

    # 去掉 explain=False 的 confounder 覆盖（它把这条标成 explains=True 让 CONFOUNDED 成立）
    for i, l in enumerate(lines):
        if "n['confounder'] = dict(n.get('confounder') or {}, explains=True)" in l \
                and i > si and i < si + 40:
            lines[i] = "        # S405 do NOT force explains=True here: that made the" \
                       " control land in CONFOUNDED instead of FAIL."
            print('neutralised forced explains=True at L%d' % (i + 1))
            break

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())