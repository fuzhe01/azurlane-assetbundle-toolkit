# S421f third gate: main() requires a KW_SWITCH keyword match (labels) before keeping a
# param. A truth-declared circle switch often has a generic name like `touch_drag7` that
# matches no keyword => dropped even though classify() would have typed it "switch".
# Fix: circle params bypass the keyword requirement.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_params_scan.py'

OLD = """            labels = [zh for kw, zh in KW_SWITCH if kw.lower() in low]
            if not labels:
                continue
            kind, why = classify(pid, e)
            if not kind:
                continue"""
NEW = """            labels = [zh for kw, zh in KW_SWITCH if kw.lower() in low]
            # S421f a truth-declared circle switch must not depend on the keyword table:
            # its id is often generic (e.g. `touch_drag7`) and matches no keyword, yet the
            # upstream truth says {circle:true,type:2,target:N} => it IS a clickable switch.
            _is_circle = pid in _CIRCLE_PARAMS_CACHE
            if not labels and not _is_circle:
                continue
            kind, why = classify(pid, e)
            if not kind:
                continue
            if _is_circle and not labels:
                labels = ["circle 开关"]"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S421f' in text:
        print('already patched')
        return 0
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', '\r\n' if '\r\n' in text else '\n'),
                        NEW.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())