# S407d circle_toggle: when toggle_ret.ok == false (err NO_ITEM) while truth has
# {"circle":true, "target":N}, the product cannot find the costume item at all.
# That is a product/truth mismatch, i.e. a real defect, not a spec error.
# Evidence: observed = {"toggle_ret":{"ok":false,"err":"NO_ITEM"}, "after":0.0}
#           truth   = {"circle":true, "target":10, "type":2}
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\classify_spec_failures.py'

# 在 circle 段之前插入 toggle_ret 判定
INSERT_BEFORE = "        # S407 judge circle_toggle via action_trigger.target"
BLOCK = [
    "        # S407d circle_toggle: product reported NO_ITEM for an item the truth has outright",
    "        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'circle_toggle':",
    "            tr = ((r.get('observed') or {}).get('toggle_ret')) or {}",
    "            at = row.get('action_trigger')",
    "            if tr.get('ok') is False and isinstance(at, dict) and at.get('circle'):",
    "                kind = 'A'",
    "                note = ('真源有 circle target=%s，产品 toggle 返回 %s => **真缺陷**'",
    "                        '（产品里找不到该装扮项）' % (at.get('target'), tr.get('err'))",
    "",
]


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    si = None
    for i, l in enumerate(lines):
        if INSERT_BEFORE in l:
            si = i
            break
    if si is None:
        print('FAIL: anchor not found')
        return 1
    lines[si:si] = BLOCK
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK inserted toggle_ret branch')
    return 0


if __name__ == '__main__':
    _sys.exit(main())