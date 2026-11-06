# S423 scan_costume_by_range: truth-declared circle switches must bypass the keyword gate.
# Same class of defect as §421f: the KW table (cloth/stock/shoe/...) never matches a
# generic id like `touch_drag7`, so a genuine clickable switch was dropped.
# Verified: aerbien_3 produced only 9 eye-related candidates; touch_drag7 was absent
# even though span=10 > 0.5 (passes gate A) and truth says {circle:true,type:2,target:10}.
# Fix: keep pid when it is in the truth circle set, regardless of keyword match.
# NOTE: no triple-quotes inside this file
import io
import json
import os
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_costume_by_range.py'

HELPER = [
    '# S423 upstream truth: declares which params are genuine circle switches.',
    '# These must bypass the keyword-table gate (generic ids like touch_drag7 match',
    '# no keyword, yet they are real clickable switches).',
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

OLD = """                labels = [zh for kw, zh in KW if kw in low]
                if not labels:
                    continue"""
NEW = """                labels = [zh for kw, zh in KW if kw in low]
                # S423 truth-declared circle switches bypass the keyword gate:
                # their ids are generic and match no keyword, but they ARE switches.
                # Verified: aerbien_3/touch_drag7 (span=10, truth circle target=10)
                # was dropped here, so costume_params.json never got it and
                # __l2CostumeById later answered NO_ITEM.
                _is_circle = nm in CIRCLE_PARAMS
                if not labels and not _is_circle:
                    continue
                if _is_circle and not labels:
                    labels = ["circle 开关"]"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    if 'S423' in text:
        print('already patched')
        return 0
    # ① 插 helper（放在 KW 定义之后）
    anchor = '# 明确排除：动作/视线/呼吸逐帧驱动'
    if anchor not in text:
        print('FAIL: cannot find KW anchor')
        return 1
    text = text.replace(anchor, '\n'.join(HELPER).replace('\n', nl) + nl + anchor, 1)
    # ② 改闸
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: gate anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched keyword gate with truth exemption')
    return 0


if __name__ == '__main__':
    _sys.exit(main())