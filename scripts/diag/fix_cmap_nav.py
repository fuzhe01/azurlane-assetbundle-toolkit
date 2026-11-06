# S415 add nav_to_model to run_costume_map too (it was only added to run_action and
# run_state_set). Without it, costume_map specs for aerbien_3 run on the previous model's
# page, so its costume table legitimately lacks those triggers.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
CALL = 'nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.strip().startswith('def run_costume_map('):
            si = i
            break
    if si is None:
        print('FAIL: cannot find run_costume_map')
        return 1
    # 检查函数体内是否已有 nav 调用
    ei = si + 1
    while ei < len(lines) and not (lines[ei].startswith('def ') and ei > si):
        if 'nav_to_model(' in lines[ei]:
            print('already has nav in run_costume_map')
            return 0
        ei += 1
    # 插在函数体第一行（docstring 之后）
    ins = si + 1
    while ins < len(lines) and (lines[ins].strip().startswith('#')
                                or lines[ins].strip().startswith('"""')
                                or lines[ins].strip() == ''
                                or (lines[ins].strip().startswith('"""')
                                    and not lines[ins].strip().endswith('"""'))):
        ins += 1
        # 跳过整个 docstring
        if lines[ins - 1].strip().startswith('"""') and not lines[ins - 1].strip().endswith('"""'):
            while ins < len(lines) and not lines[ins].strip().endswith('"""'):
                ins += 1
            ins += 1
    lines.insert(ins, '    ' + CALL)
    print('inserted nav at L%d (run_costume_map)' % (ins + 1))
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    return 0


if __name__ == '__main__':
    _sys.exit(main())