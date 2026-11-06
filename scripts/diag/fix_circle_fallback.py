# S422b fix over-broad S421d: the circle exemption must ONLY act as a fallback when the
# normal classification would have dropped the param (distinct <= 1). It must NOT
# override an existing slider/switch verdict.
# Verified regression: aijier_3's touch_drag1..3 were 'slider' before, became 'switch'
# after, and touch_drag4 disappeared => 83 items lost across the library.
# Correct rule:
#   1) normal classify first (using real curve values)
#   2) if it returns None AND pid is a truth circle switch => fall back to "switch"
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'

OLD = """    if name in _CIRCLE_PARAMS_CACHE:
        _sv, _tv = _CIRCLE_PARAMS_CACHE.get(name, (None, None))
        _a = _sv if isinstance(_sv, (int, float)) else 0
        _b = _tv if isinstance(_tv, (int, float)) else 1
        return "switch", "truth circle 开关（start=%s target=%s）" % (_sv, _tv)
    if not vals:
        return None, None"""

NEW = """    # S422b ORDER MATTERS: classify from the REAL curve values first; the truth-circle
    # flag is only a fallback for params that would otherwise be dropped.
    # Rationale (measured regression): applying the exemption first rewrote aijier_3's
    # touch_drag1..3 from 'slider' to 'switch' and dropped touch_drag4 => 83 items lost
    # library-wide.
    _circle_fallback = None
    if name in _CIRCLE_PARAMS_CACHE:
        _sv, _tv = _CIRCLE_PARAMS_CACHE.get(name, (None, None))
        _circle_fallback = ("switch",
                            "truth circle 开关（start=%s target=%s）" % (_sv, _tv))
    if not vals:
        if _circle_fallback:
            return _circle_fallback
        return None, None"""

OLD2 = """    if distinct <= 1:
        return None, None                       # 恒定 = 无可调空间"""

NEW2 = """    if distinct <= 1:
        if _circle_fallback:
            return _circle_fallback             # S422b truth circle 兜底
        return None, None                       # 恒定 = 无可调空间"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: anchor1 not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    if OLD2 not in text.replace('\r\n', '\n'):
        print('WARN: anchor2 not found')
    else:
        text = text.replace(OLD2.replace('\n', nl), NEW2.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK (fallback order fixed)')
    return 0


if __name__ == '__main__':
    _sys.exit(main())