# S399 step 9: replace fixed sleep(3.0)+snap with wait-until-visible (with timeout)
# Rationale: the curve 0->4->8->12 advances over several seconds and the duration
# varies between runs (observed +3s => param=12 in one run, 2.4/2.5/2.6 in three others).
# Sampling at a FIXED instant therefore reads either the settled state or a mid-curve
# value depending on timing - that is an instrument defect, not a product defect.
# Correct judgment: "after trigger, opacity>0.5 must EVENTUALLY appear" => wait for it.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'

WAIT_VISIBLE = [
    "    def _wait_visible(max_s=20.0):",
    "        # S399 wait until max opacity > 0.5 (or timeout). Returns the final snap.",
    "        # Judgment is \"must EVENTUALLY become visible\", not \"visible at t=3s\".",
    "        t0 = time.time()",
    "        last = None",
    "        while time.time() - t0 < max_s:",
    "            mx, vals, pv = snap('probe')",
    "            last = (mx, vals, pv)",
    "            if mx is not None and mx > 0.5:",
    "                return mx, vals, pv, round(time.time() - t0, 2)",
    "            time.sleep(0.4)",
    "        return last[0], last[1], last[2], round(time.time() - t0, 2)",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_wait_visible' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找 `_settle()   # S398 ...` + `time.sleep(3.0)` + `late_max, late_vals, late_pv = snap(...)`
    target = None
    for i, l in enumerate(lines):
        if 'time.sleep(3.0)' in l:
            target = i
            break
    if target is None:
        print('FAIL: cannot find time.sleep(3.0)')
        return 1
    # 往上吞掉可能的 _settle() 行
    si = target
    while si > 0 and lines[si - 1].strip().startswith('_settle()'):
        si -= 1
    # 往下吞掉 snap 赋值行
    ei = target
    while ei + 1 < len(lines) and not lines[ei].strip().startswith('late_max'):
        ei += 1
    print('replace L%d~L%d:' % (si + 1, ei + 1))
    for k in range(si, ei + 1):
        print('   ', repr(lines[k][:80]))
    newline = [
        '    late_max, late_vals, late_pv, _waited = _wait_visible(20.0)',
        "    print(f'  waited {_waited}s for visibility')",
    ]
    lines[si:ei + 1] = newline

    # 在 _settle 定义之后插入 _wait_visible
    for i, l in enumerate(lines):
        if l.strip().startswith('def _settle('):
            j = i
            while j < len(lines) and not lines[j].strip().startswith('return d'):
                j += 1
            lines[j + 1:j + 1] = [''] + WAIT_VISIBLE
            print('inserted _wait_visible after _settle')
            break

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())