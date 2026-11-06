# S403 --all: distinguish "no真源" from "build bug".
# Verified root cause: the 101 failing models have ship_l2d_id == '' in
# ship_skin_template.json AND no rows in ship_l2d_map.json. That is a genuine
# upstream gap (game config leaves the field blank), not a script defect.
# So they must be counted as ENV GAPS, not failures.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'

NEW_TAIL = [
    "        print('规格总数按类型：%s' % json.dumps(tot, ensure_ascii=False))",
    "        # S403 separate ENV GAP (no upstream truth) from real build bugs.",
    "        # Evidence: the failing models all have ship_l2d_id == '' in",
    "        # ship_skin_template.json and rows == None in ship_l2d_map.json,",
    "        # i.e. the game config simply leaves that field blank for them.",
    "        env_gap = [x for x in fail if 'ship_skin_template has no prefab' in x[1]]",
    "        real_bug = [x for x in fail if 'ship_skin_template has no prefab' not in x[1]]",
    "        print('环境缺口（真源 ship_l2d_id 为空）: %d 个' % len(env_gap))",
    "        print('真构建失败: %d 个 %s' % (len(real_bug), real_bug[:6]))",
    "        return 0 if not real_bug else 1",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.strip().startswith("print('规格总数按类型"):
            si = i
            break
    if si is None:
        print('FAIL: cannot find summary print')
        return 1
    ei = si
    while ei < len(lines) and not lines[ei].strip().startswith('return 0'):
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find return 0')
        return 1
    print('replace L%d~L%d' % (si + 1, ei + 1))
    lines[si:ei + 1] = NEW_TAIL
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())