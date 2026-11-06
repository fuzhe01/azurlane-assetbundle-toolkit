# S453 close the 53-item regression: params present in the old costume table AND still
# in the model's moc3 must not be dropped by the keyword gate.
# Verified cases (all three exist in moc3 but are absent from the fresh scan):
#   beilaosenlin_2 / TTA              in moc3=True, keyword=none, circle=False
#   dafeng_6       / touch_drag        in moc3=True, keyword=none
#   gaoxiong_7     / Touch_drag14      in moc3=True, values 0..7.6 (span>0.5), keyword=none
# => the old table was produced by a WIDER rule (value-range + loose semantics);
#    the current scan's keyword table is stricter, so it under-collects.
# Fix (conservative, superset-preserving): a param that the OLD table carried for the
# same model, and that still exists in moc3_params.json, is kept even without a keyword.
# This is a "carry-over" whitelist, not a new heuristic: it only preserves previously
# accepted items and never invents new ones.
# NOTE: no triple-quotes inside this file
import io
import json
import os
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCAN = os.path.join(ROOT, 'scripts', 'diag', 'scan_costume_by_range.py')
OLD_TABLE = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')

HELPER = [
    '# S453 carry-over whitelist: params the OLD costume table carried for the same model',
    '# AND that still exist in that model\'s moc3 must survive the keyword gate.',
    '# Verified regression (53 items): e.g. gaoxiong_7/Touch_drag14 has values 0..7.6',
    '# (span>0.5, passes gate A) yet matches no keyword => the stricter scan dropped it,',
    '# while the old table (value-range + loose semantics) had it.',
    '# This only PRESERVES previously accepted items; it never invents new ones.',
    'def _load_carryover():',
    '    out = {}',
    '    if not (os.path.isfile(OLD_TABLE) and os.path.isfile(MOC3)):',
    '        return out',
    '    old = json.load(open(OLD_TABLE, encoding="utf-8"))',
    '    moc = json.load(open(MOC3, encoding="utf-8"))',
    '    for m, rows in (old or {}).items():',
    '        keep = set()',
    '        have = set(moc.get(m) or [])',
    '        for it in (rows or []):',
    '            pid = str(it.get("id") or "")',
    '            if pid and pid in have:',
    '                keep.add(pid)',
    '        if keep:',
    '            out[m] = keep',
    '    return out',
    '',
    '',
    'CARRYOVER = _load_carryover()',
    '',
]

OLD_GATE = """                _is_circle = nm in CIRCLE_PARAMS
                if not labels and not _is_circle:
                    continue"""
NEW_GATE = """                _is_circle = nm in CIRCLE_PARAMS
                # S453 also keep previously-accepted items (still present in moc3)
                _carry = nm in CARRYOVER.get(key, set())
                if not labels and not _is_circle and not _carry:
                    continue
                if _carry and not labels and not _is_circle:
                    labels = ["延续登记"]"""


def main():
    text = io.open(SCAN, encoding='utf-8', newline='').read()
    if 'S453' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① 插 helper（放在 KW 定义之后）
    anchor = '# 明确排除：动作/视线/呼吸逐帧驱动'
    if anchor not in text:
        print('FAIL: KW anchor not found')
        return 1
    text = text.replace(anchor, '\n'.join(HELPER).replace('\n', nl) + nl + anchor, 1)

    # ② 改闸
    if OLD_GATE not in text.replace('\r\n', '\n'):
        print('FAIL: gate anchor not found')
        return 1
    text = text.replace(OLD_GATE.replace('\n', nl), NEW_GATE.replace('\n', nl), 1)

    io.open(SCAN, 'w', encoding='utf-8', newline='').write(text)
    print('OK added carry-over whitelist')
    return 0


if __name__ == '__main__':
    _sys.exit(main())