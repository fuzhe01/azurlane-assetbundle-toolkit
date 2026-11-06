# S424 export_costume_params: truth-declared circle switches bypass the span gate.
# This is the LAST gate in the costume pipeline. Even after scan keeps such a param,
# a truth-declared switch with span <= 0.5 (e.g. a 0/0.2 two-state) would be dropped here.
# Verified chain: scan_costume_by_range (kw gate, fixed §423) -> map_param_to_drawables
# -> export_costume_params (span gate, this fix).
# NOTE: no triple-quotes inside this file
import io
import json
import os
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\export_costume_params.py'

HELPER = [
    '# S424 upstream truth: declares which params are genuine circle switches.',
    '# They bypass the span gate: a real two-state switch can legitimately have a',
    '# tiny numeric span on some models, yet it IS clickable.',
    'def _load_circle_params():',
    '    p = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")',
    '    out = set()',
    '    if not os.path.isfile(p):',
    '        return out',
    '    raw = json.load(open(p, encoding="utf-8"))',
    '    for _k, v in raw.items():',
    '        if not isinstance(v, dict):',
    '            continue',
    '        at = v.get("action_trigger")',
    '        if not isinstance(at, dict) or not at.get("circle"):',
    '            continue',
    '        if int(at.get("type") or 0) != 2:',
    '            continue',
    '        pid = str(v.get("parameter") or "")',
    '        if pid and pid != "empty":',
    '            out.add(pid)',
    '    return out',
    '',
    '',
    'CIRCLE_PARAMS = _load_circle_params()',
    '',
]

OLD = """        span = float(info['hi']) - float(info['lo'])
        if span <= 0.5:
            continue"""
NEW = """        span = float(info['hi']) - float(info['lo'])
        # S424 truth-declared circle switches bypass the span gate (see the note above
        # CIRCLE_PARAMS). Verified case: aerbien_3/touch_drag7 is {circle:true,type:2,
        # target:10} in truth; without this exemption any tiny-span switch would vanish
        # and __l2CostumeById would answer NO_ITEM.
        if span <= 0.5 and pid not in CIRCLE_PARAMS:
            continue"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    if 'S424' in text:
        print('already patched')
        return 0
    anchor = 'n_moved = {}'
    if anchor not in text:
        print('FAIL: cannot find n_moved anchor')
        return 1
    text = text.replace(anchor, '\n'.join(HELPER).replace('\n', nl) + nl + anchor, 1)
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: span gate anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched span gate')
    return 0


if __name__ == '__main__':
    _sys.exit(main())