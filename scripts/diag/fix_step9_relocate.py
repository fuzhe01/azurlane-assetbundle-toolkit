# S399b relocate the misplaced _wait_visible block: put it AFTER _settle's full body
# (previous patch inserted it inside _settle's while loop => IndentationError)
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'

# _settle 的完整正确结尾（原样），随后是 _wait_visible
SETTLE_TAIL = [
    "                else:",
    "                    same = 0",
    "                prev = pv",
    "            time.sleep(0.15)",
    "        return d",
    "",
    "    def _wait_visible(max_s=20.0):",
    "        # S399 wait until max opacity > 0.5 (or timeout). Returns (mx, vals, pv, waited).",
    "        # Judgment is: opacity must EVENTUALLY exceed 0.5, NOT \"exceeds at t=3s\".",
    "        # Rationale: the curve 0->4->8->12 advances over several seconds and the",
    "        # duration varies between runs (observed +3s => param=12 once, but 2.4/2.5/2.6",
    "        # three other times). Sampling at a FIXED instant therefore reads either the",
    "        # settled state or a mid-curve value depending on timing => instrument defect.",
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
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找到被插错的位置：从 "def _wait_visible" 起，到 "return last[0]" 结束
    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('def _wait_visible('):
            si = i
            break
    if si is None:
        print('FAIL: cannot find _wait_visible')
        return 1
    for k in range(si, min(si + 20, len(lines))):
        if 'return last[0]' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find its tail')
        return 1
    print('remove misplaced _wait_visible L%d~L%d (%d lines)' % (si + 1, ei + 1, ei - si + 1))
    del lines[si:ei + 1]

    # 现在 _settle 的尾部被破坏了（因为它前面多出了 def），重建尾部
    # 找到 _settle 的 "        return d" 前的位置：从 "def _settle(" 起往后扫到第一个
    # 属于它的结尾（缩进 8 的 return d）
    sj = None
    for i, l in enumerate(lines):
        if l.strip().startswith('def _settle('):
            sj = i
            break
    if sj is None:
        print('FAIL: cannot find _settle')
        return 1
    # 从 sj 向后找第一处 "        return d"（属 _settle 的结尾）
    k = sj
    while k < len(lines) and lines[k].strip() != 'return d':
        k += 1
    if k >= len(lines):
        print('FAIL: cannot find _settle return d')
        return 1
    # 检查 k 之后到下一处 dedent(>=4 spaces 且非空，不以 12 空格缩进)
    print('_settle ends at L%d' % (k + 1))
    lines[k + 1:k + 1] = [''] + SETTLE_TAIL[6:]   # 只插 _wait_visible 部分（SETTLE_TAIL[6:]）

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())