# S457 CARRYOVER could not work as written: `result[key] = cands` (L239) dumps only the
# POST-GATE candidates, so a carry-over param that the gate dropped is simply absent from
# the JSON and the whitelist has nothing to act on.
# Verified: gaoxiong_7 dump has 6 entries while moc3 has 275 params, and Touch_drag14
# (which IS in ranges with span 7.6) never reaches the file.
# => the carry check must see the FULL params dict, which it already does (it runs inside
#    the `for nm, v in params.items()` loop). The reason it still failed is that
#    CARRYOVER was loaded from a file that did not exist at scan time OR the gate order
#    skipped the carry branch. Fix: also dump the full param set so the carry-over can be
#    audited offline, and assert that every CARRYOVER id is present in the output.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_costume_by_range.py'

OLD_DUMP = "    json.dump(result, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)"
NEW_DUMP = """    # S457 also dump the FULL per-model param dict (pre-gate), so the carry-over
    # whitelist can be audited offline and a gate regression is visible as
    # "param exists in full dump but missing from candidates".
    full_path = os.path.join(OUT, 'costume_full_params.json')
    json.dump(FULL, open(full_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('全量参数快照 -> %s' % full_path)
    # S457 self-check: every CARRYOVER id that still exists in the full dump MUST appear
    # in the candidates. If not, the gate order is wrong.
    missing_carry = []
    for k2, ids in CARRYOVER.items():
        got = set((result.get(k2) or {}).keys())
        fullk = set((FULL.get(k2) or {}).keys())
        for pid in ids:
            if pid in fullk and pid not in got:
                missing_carry.append((k2, pid))
    if missing_carry:
        print('!! 延续白名单未生效 %d 项（前 8）: %s'
              % (len(missing_carry), missing_carry[:8]))
    else:
        print('延续白名单自检: 全部生效')
    json.dump(result, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)"""

OLD_INIT = "    result = {}"
NEW_INIT = "    result = {}\n    FULL = {}   # S457 全量参数快照（pre-gate）"
OLD_ASSIGN = "            params = d['params']"
NEW_ASSIGN = "            params = d['params']\n            FULL[key] = params   # S457"


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S457' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    n = 0
    if OLD_INIT in text.replace('\r\n', '\n'):
        text = text.replace(OLD_INIT.replace('\n', nl), NEW_INIT.replace('\n', nl), 1)
        n += 1
    if OLD_ASSIGN in text.replace('\r\n', '\n'):
        text = text.replace(OLD_ASSIGN.replace('\n', nl), NEW_ASSIGN.replace('\n', nl), 1)
        n += 1
    if OLD_DUMP in text.replace('\r\n', '\n'):
        text = text.replace(OLD_DUMP.replace('\n', nl), NEW_DUMP.replace('\n', nl), 1)
        n += 1
    if n == 0:
        print('FAIL: no anchor matched')
        return 1
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched %d point(s)' % n)
    return 0


if __name__ == '__main__':
    _sys.exit(main())