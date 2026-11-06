# S420 costume export: a truth-declared circle switch MUST be kept even when its
# motion-curve values look flat.
# Verified defect (S419): aerbien_3 / touch_drag7 has action_trigger {circle:true,
# type:2, target:10} in the upstream truth, but the export gate
#   `if len(set(vals)) < 2: continue`
# dropped it, because across all motions that parameter appears in only one group
# ('wedding') with a const curve. Result: runtime STATE_TOGGLES has it, but
# costume_params.json (used by __l2CostumeById) does not => NO_ITEM.
# Fix: treat the upstream circle flag as authoritative; the curve variance is only a
# secondary signal.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\l2d_costume_export.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S420' in text:
        print('already patched')
        return 0

    # ① 顶部加真源路径与 circle 集合构建
    anchor = 'def main():'
    if anchor not in text:
        print('FAIL: cannot find main()')
        return 1
    helper = [
        '# S420 upstream truth (ship_l2d.json) declares which params are real circle',
        '# switches. That flag is AUTHORITATIVE; the motion-curve variance used below is',
        '# only a secondary signal. Verified defect: aerbien_3/touch_drag7 is',
        '# {circle:true,type:2,target:10} in truth yet appears in just one motion group',
        '# with a CONST curve, so the <=2-values gate dropped it => runtime table had it',
        '# while costume_params.json did not => __l2CostumeById returned NO_ITEM.',
        'TRUTH = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")',
        '',
        '',
        'def load_circle_params():',
        '    """Return the set of parameter ids the upstream truth marks as circle switches."""',
        '    if not os.path.isfile(TRUTH):',
        '        return set()',
        '    raw = json.load(open(TRUTH, encoding="utf-8"))',
        '    ids = set()',
        '    for _k, v in raw.items():',
        '        if not isinstance(v, dict):',
        '            continue',
        '        at = v.get("action_trigger")',
        '        if isinstance(at, dict) and at.get("circle") and int(at.get("type") or 0) == 2:',
        '            pid = str(v.get("parameter") or "")',
        '            if pid and pid != "empty":',
        '                ids.add(pid)',
        '    return ids',
        '',
        '',
    ]
    # ROOT 变量是否已定义
    has_root = 'ROOT' in text
    if not has_root:
        print('WARN: ROOT not defined in this file; will use os.path.abspath chain')
        helper = [h.replace('os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")',
                            'os.path.join(HERE, "..", "..", "inputs", "azdata", "ship_l2d.json")')
                  for h in helper]

    text = text.replace(anchor, '\n'.join(helper) + anchor, 1)

    # ② 闸门豁免
    old_gate = '            if len(set(vals)) < 2:\n                continue'
    new_gate = (
        '            # S420 exemption: a truth-declared circle switch must be kept even if\n'
        '            # its motion curves look flat (see the note above TRUTH).\n'
        '            if len(set(vals)) < 2 and pid not in circle_ids:\n'
        '                continue'
    )
    if old_gate not in text.replace('\r\n', '\n'):
        print('FAIL: gate anchor not found')
        return 1
    text = text.replace(old_gate.replace('\n', '\r\n' if '\r\n' in text else '\n'),
                        new_gate.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)

    # ③ main 里加载 circle_ids
    old_main = '    raw = json.load(open(SRC, encoding="utf-8"))'
    new_main = old_main + '\n    circle_ids = load_circle_params()   # S420'
    if old_main.replace('"', chr(34)) in text:
        pass
    if old_main in text:
        text = text.replace(old_main, new_main, 1)
    else:
        print('WARN: main body anchor not found')

    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched export gate')
    return 0


if __name__ == '__main__':
    _sys.exit(main())