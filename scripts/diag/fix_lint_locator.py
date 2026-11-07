# S477b 修 lint_js_block.py 的 JS 块定位（用行号，避开 docstring）
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\lint_js_block.py'
Q3 = chr(34) * 3

OLD_A = "    i = src.find('= ' + Q3)"
NEW_A = "    all_lines = src.split(chr(10))"
OLD_B = "    j = src.find(Q3, i + 5)"
NEW_B = ("    idx = [k for k, l in enumerate(all_lines) if Q3 in l]")
OLD_C = """    if i < 0 or j < 0:
        print('FAIL: cannot locate JS block')
        return 1"""
NEW_C = """    idx = [k for k in idx if k > 6]
    if len(idx) < 2:
        print('FAIL: cannot locate JS block, idx=%s' % idx)
        return 1"""
OLD_D = "    js = src[i + len('= ' + Q3):j]"
NEW_D = "    js = chr(10).join(all_lines[idx[0] + 1:idx[-1]])"


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    n = 0
    for old, new in ((OLD_A, NEW_A), (OLD_B, NEW_B), (OLD_C, NEW_C), (OLD_D, NEW_D)):
        if old in text:
            text = text.replace(old, new, 1)
            n += 1
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('replaced %d/4' % n)
    return 0


if __name__ == '__main__':
    _sys.exit(main())