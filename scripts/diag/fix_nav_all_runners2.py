# S416b correct target names: run_circle (not run_circle_toggle), plus run_no_param_write
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
CALL = 'nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")'
TARGETS = ['def run_circle(', 'def run_no_param_write(']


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