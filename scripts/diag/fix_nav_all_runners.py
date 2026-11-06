# S416 add nav_to_model to the remaining runners (circle_toggle / state_set helpers)
# Same root cause as §409/§415: without navigating to the spec's own model, the page
# still shows the previous model, so its costume table / actions legitimately lack the
# target => false FAIL/NO_ITEM.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
CALL = 'nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")'
TARGETS = ['def run_circle_toggle(', 'def run_state_set(']


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    inserted = 0
    for tname in TARGETS:
        si = None
        for i, l in enumerate(lines):
            if l.strip().startswith(tname):
                si = i
                break
        if si is None:
            print('WARN: cannot find %s' % tname)
            continue
        # 已有 nav 则跳过
        ei = si + 1
        has = False
        while ei < len(lines) and not (lines[ei].startswith('def ') and ei > si):
            if 'nav_to_model(' in lines[ei]:
                has = True
                break
            ei += 1
        if has:
            print('%s already has nav' % tname)
            continue
        # 跳过 docstring/注释后插入
        ins = si + 1
        in_doc = False
        while ins < len(lines):
            s = lines[ins].strip()
            if in_doc:
                ins += 1
                if s.endswith('"""'):
                    in_doc = False
                continue
            if s.startswith('"""'):
                in_doc = not s.endswith('"""')
                ins += 1
                continue
            if s == '' or s.startswith('#'):
                ins += 1
                continue
            break
        lines.insert(ins, '    ' + CALL)
        inserted += 1
        print('inserted nav into %s at L%d' % (tname, ins + 1))

    if inserted:
        io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('total inserted %d' % inserted)
    return 0


if __name__ == '__main__':
    _sys.exit(main())