# S414 costume_map: wait for the costume table before reading it.
# ROOT CAUSE (verified by independent probe): on aerbien_3 the page DOES have
#   touchdrag6->touch_drag6, touchdrag7->touch_drag7, touchdrag13->touch_drag13,
# but eval reported all three missing. The probe waited ~3s after model ready;
# eval reads STOGS immediately. STOGS = STATE_TOGGLES[sk.key], which is filled by
# the async optional-table loader => reading too early yields an empty list.
# Fix: poll until stogs() is non-empty (bounded), then evaluate.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'

OLD = """    rows = ob.stogs()
    if rows is None:"""
NEW = """    # S414 the costume table is filled asynchronously (STOGS = STATE_TOGGLES[sk.key]
    # comes from the optional-table loader). Reading it immediately after model-ready
    # yields an EMPTY list, which then looks like "trigger missing".
    # Verified: an independent probe that waits ~3s sees the exact entries eval reported
    # missing (aerbien_3 has touchdrag6/7/13 all present).
    rows = ob.stogs()
    _t0 = time.time()
    while (rows is None or not rows) and time.time() - _t0 < 8.0:
        time.sleep(0.4)
        rows = ob.stogs()
    if rows is None:"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S414' in text:
        print('already patched')
        return 0
    if OLD not in text:
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD, NEW.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())