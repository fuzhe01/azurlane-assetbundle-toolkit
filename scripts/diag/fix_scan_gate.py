# S421 scan gate: keep truth-declared circle params even when their motion curve is
# const (Segments shorter than the usual >=3 check).
# Root cause chain (verified):
#   l2d_costume_params_scan.py L113  `if not pid or len(segs) < 3: continue`
#   drops aerbien_3/touch_drag7 because its only appearance is a const curve
#   (Segments = [0, 0, 0, 2.5, 0], 5 elements) in the single group 'wedding'.
#   Then l2d_costume_export.py's `len(set(vals)) < 2` gate also drops it.
#   The upstream truth says {circle:true, type:2, target:10} => must be kept.
# Fix: build the circle set from truth and exempt those pids from BOTH shape gates.
# The value for such a param comes from truth start_value/target, not the curve.
# NOTE: no triple-quotes inside this file
import io
import json
import os
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S421' in text:
        print('already patched')
        return 0

    # ① 加 truth 加载器（放在 ranges_of 之前）
    anchor = 'def ranges_of(mdir):'
    if anchor not in text:
        print('FAIL: cannot find ranges_of')
        return 1
    helper = [
        '# S421 the upstream truth declares which params are genuine circle switches.',
        '# Those must survive BOTH shape gates (curve segments count / distinct values),',
        '# because a switch can legitimately appear in just one motion with a const curve.',
        '# Verified case: aerbien_3/touch_drag7 = {circle:true,type:2,target:10} in truth,',
        '# yet its only motion curve is const => dropped => costume table gap =>',
        '# __l2CostumeById returned NO_ITEM.',
        'def load_circle_params():',
        '    """pid -> (start_value, target) for every truth-declared circle switch."""',
        '    out = {}',
        '    if not os.path.isfile(TRUTH):',
        '        return out',
        '    raw = json.load(open(TRUTH, encoding="utf-8"))',
        '    for _k, v in raw.items():',
        '        if not isinstance(v, dict):',
        '            continue',
        '        at = v.get("action_trigger")',
        '        if not isinstance(at, dict) or not at.get("circle"):',
        '            continue',
        '        if int(at.get("type") or 0) != 2:',
        '            continue',
        '        pid = str(v.get("parameter") or "")',
        '        if not pid or pid == "empty":',
        '            continue',
        '        out[pid] = (v.get("start_value"), at.get("target"))',
        '    return out',
        '',
        '',
    ]
    text = text.replace(anchor, '\n'.join(helper) + anchor, 1)

    # ② 闸门豁免：把 `len(segs) < 3` 改成 circle 豁免
    old = '            if not pid or len(segs) < 3:'
    new = ('            # S421 exempt truth-declared circle switches from the shape gate:'
           ' a switch\n'
           '            # may legitimately appear in one motion as a const curve.\n'
           '            if not pid or (len(segs) < 3 and pid not in _CIRCLE):')
    if old not in text.replace('\r\n', '\n'):
        print('FAIL: shape-gate anchor not found')
        return 1
    text = text.replace(old.replace('\n', '\r\n' if '\r\n' in text else '\n'),
                        new.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)

    # ③ ranges_of 里拿到 _CIRCLE（用模块级变量更简单）
    old2 = 'def ranges_of(mdir):'
    new2 = old2 + '\n    _CIRCLE = _CIRCLE_PARAMS_CACHE'
    text = text.replace(old2, new2, 1)

    # ④ 模块级缓存
    old3 = 'def load_circle_params():'
    text = text.replace(old3,
                        '_CIRCLE_PARAMS_CACHE = {}\n\n\n' + old3, 1)
    # 在 main 开头填缓存
    for cand in ('def main():', 'if __name__'):
        if cand in text:
            text = text.replace(cand,
                                'def _init_circle():\n'
                                '    global _CIRCLE_PARAMS_CACHE\n'
                                '    _CIRCLE_PARAMS_CACHE = load_circle_params()\n'
                                '\n\n' + cand, 1)
            break

    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched scan gate')
    return 0


if __name__ == '__main__':
    _sys.exit(main())