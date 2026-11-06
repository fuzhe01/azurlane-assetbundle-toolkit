# S421d classify(): a truth-declared circle switch must be typed as "switch" even when
# the motion curves give it a single constant value (distinct <= 1 => previously
# returned None => the param was dropped entirely).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'

OLD = """    vals = sorted(e["vals"])
    if not vals:
        return None, None
    lo, hi = vals[0], vals[-1]
    span = hi - lo
    distinct = len(vals)
    if distinct <= 1:
        return None, None                       # 恒定 = 无可调空间"""
NEW = """    vals = sorted(e["vals"])
    # S421d a truth-declared circle switch is authoritative: even if the motion curves
    # pin it to a single value, it IS a clickable switch. Verified case:
    # aerbien_3/touch_drag7 appears only in 'wedding' as a const curve, yet truth says
    # {circle:true,type:2,target:10}; without this exemption it was dropped entirely and
    # `__l2CostumeById` later answered NO_ITEM.
    if name in _CIRCLE:
        _sv, _tv = _CIRCLE.get(name, (None, None))
        _a = _sv if isinstance(_sv, (int, float)) else 0
        _b = _tv if isinstance(_tv, (int, float)) else 1
        return "switch", "truth circle 开关（start=%s target=%s）" % (_sv, _tv)
    if not vals:
        return None, None
    lo, hi = vals[0], vals[-1]
    span = hi - lo
    distinct = len(vals)
    if distinct <= 1:
        return None, None                       # 恒定 = 无可调空间"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S421d' in text:
        print('already patched')
        return 0
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: classify anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', '\r\n' if '\r\n' in text else '\n'),
                        NEW.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())