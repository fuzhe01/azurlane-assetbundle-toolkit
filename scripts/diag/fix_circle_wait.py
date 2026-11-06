# S417 run_circle: after navigating to the spec's model, wait for the costume table
# (STOGS) to be non-empty before calling __l2CostumeById. Otherwise it returns NO_ITEM
# because the async optional-table loader has not populated STOGS yet.
# Verified pattern: run_costume_map needed the same wait (§414).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'

OLD = """    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    i, e = sp['input'], sp['expect']"""
NEW = """    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    # S417 after navigation the costume table is reloaded ASYNCHRONOUSLY
    # (STOGS = STATE_TOGGLES[sk.key] from the optional-table loader). Calling
    # __l2CostumeById too early returns {ok:false, err:'NO_ITEM'} for an item that
    # really exists on this model => false FAIL. Wait until non-empty (bounded).
    _t0 = time.time()
    while time.time() - _t0 < 8.0:
        _r = ob.stogs()
        if _r:
            break
        time.sleep(0.4)
    i, e = sp['input'], sp['expect']"""


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S417' in text:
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