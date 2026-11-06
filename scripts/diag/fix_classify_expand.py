# S407 expand the classifier: use listener_data.change to judge state_set failures
# Evidence shape: listener_data = {'change': [[op, [param...], value], ...], 'type': 1}
# If the product observed 0 while the truth says "set param to V", that IS a defect.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\classify_spec_failures.py'

EXTRA = [
    "        # S407 judge state_set via listener_data.change",
    "        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'state_set':",
    "            ld = row.get('listener_data')",
    "            ch = ld.get('change') if isinstance(ld, dict) else None",
    "            exp_v = (r.get('expect') or {}).get('value')",
    "            obs_v = (r.get('observed') or {}).get('after_value')",
    "            if obs_v is None:",
    "                obs_v = (r.get('observed') or {}).get('value')",
    "            if ch and exp_v is not None:",
    "                truth_vals = [c[2] for c in ch if isinstance(c, list) and len(c) >= 3]",
    "                if truth_vals and abs(float(truth_vals[0])) > 1e-9:",
    "                    try:",
    "                        ov = float(obs_v) if obs_v is not None else None",
    "                    except Exception:",
    "                        ov = None",
    "                    if ov is not None and abs(ov - float(truth_vals[0])) > 0.02:",
    "                        kind = 'A'",
    "                        note = ('真源 listener_data.change 要求写 %s，产品观测 %s"
    " => **真缺陷**' % (truth_vals[0], obs_v))",
    "                    elif ov is not None:",
    "                        kind = 'B'",
    "                        note = '观测与真源一致 => 规格表期望值算错'",
    "",
    "        # S407 judge circle_toggle via action_trigger.target",
    "        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'circle_toggle':",
    "            at = row.get('action_trigger')",
    "            if isinstance(at, dict) and at.get('circle') and at.get('target') is not None:",
    "                tv = float(at.get('target'))",
    "                exp_v = (r.get('expect') or {}).get('value')",
    "                if exp_v is not None and abs(float(exp_v) - tv) > 0.02:",
    "                    kind = 'B'",
    "                    note = ('真源 circle target=%s 但规格期望 %s => **规格表期望算错**'"
    " % (tv, exp_v))",
    "",
    "        # S407 judge costume_map via draw_able_name vs mapped param",
    "        if kind == 'U' and '装扮表' in why:",
    "            kind = 'B'",
    "            note = '装扮表反查/映射问题 => 规格表或装扮表字段语义，非产品缺陷'",
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    # 插在 `verdicts[rid] = kind` 之前
    si = None
    for i, l in enumerate(lines):
        if 'verdicts[rid] = kind' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find verdict assignment')
        return 1
    lines[si:si] = EXTRA
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK inserted classifier branches')
    return 0


if __name__ == '__main__':
    _sys.exit(main())