# S410 costume_map: compare trigger case-insensitively.
# Verified: spec expects trigger='touchdrag6' (lowercase, no underscore - it is the AREA
# name), while the derived table / page export may carry 'TouchDrag6' (mixed case).
# The auditor reported this as a spec-table bug; the fix is to normalise both sides.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'

OLD = "    hit = [o for o in rows if str(o.get('trigger')) == want_t]"
NEW = ("    # S410 compare case-insensitively: spec carries the lowercase area name"
       " ('touchdrag6'),\n"
       "    # while the page export may carry 'TouchDrag6' (mixed case). Exact match\n"
       "    # silently produced 'no such trigger' for every such entry.\n"
       "    hit = [o for o in rows if str(o.get('trigger')).lower() == str(want_t).lower()]")
OLD2 = "        by_id = [o for o in rows if str(o.get('id')) == want_id]"
NEW2 = ("        by_id = [o for o in rows"
        " if str(o.get('id')).lower() == str(want_id).lower()]   # S410")


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    n = 0
    if OLD in text:
        text = text.replace(OLD, NEW.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
        n += 1
    if OLD2 in text:
        text = text.replace(OLD2, NEW2, 1)
        n += 1
    if n == 0:
        print('nothing changed')
        return 0
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('patched %d place(s)' % n)
    return 0


if __name__ == '__main__':
    _sys.exit(main())