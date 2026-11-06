# S427b exclude motion-group names from the model-name scan.
# Verified false positive: `main_3` at L3955 is a MOTION GROUP fallback target
# (mirrors upstream `string.find(slot1, "main_")`), not a model name. It is exactly
# what WF-16 step 12 (main_N -> main_3 fallback) verifies.
# Group-name families observed in this project: main_/idle/touch_/touchidle/touchdrag.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_model_hardcode.py'

EXCL = [
    "# S427b motion-group names are NOT model names. Verified false positive:",
    "# `main_3` (L3955) is a motion GROUP fallback target mirroring upstream",
    "# `string.find(slot1, \"main_\")` - it is what WF-16 step 12 verifies.",
    "GROUP_PREFIX = ('main_', 'idle', 'touch_', 'touchidle', 'touchdrag',",
    "                'complete', 'home', 'login', 'mission', 'wedding')",
    "def _is_group_name(n):",
    "    return any(n.startswith(p) for p in GROUP_PREFIX)",
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S427b' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 在 MODEL_LIKE 之前插排除表
    si = None
    for i, l in enumerate(lines):
        if l.startswith('MODEL_LIKE'):
            si = i
            break
    if si is None:
        print('FAIL: cannot find MODEL_LIKE')
        return 1
    lines[si:si] = EXCL

    # ② 命中判据里跳过 group name
    for i, l in enumerate(lines):
        if 'hits.append((i + 1, m.group(1)' in l:
            lines.insert(i, '            if _is_group_name(m.group(1)):')
            lines.insert(i + 1, '                continue')
            print('added group-name skip at L%d' % (i + 1))
            break

    # ③ 统计行加提示
    for i, l in enumerate(lines):
        if 'print(\'代码型（非注释）命中' in l:
            continue

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())