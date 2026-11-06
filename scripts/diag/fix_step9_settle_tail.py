# S399c fix the split _settle body: restore its tail (else/same=0/prev=pv/sleep/return d)
# and remove the stray orphan copy that landed after _wait_visible.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 删掉错位残段：位于 _wait_visible 的 `return last[0]...` 之后的
    #    "else:" / "same = 0" / "prev = pv" / "time.sleep(0.15)" / "return d"
    si = None
    for i, l in enumerate(lines):
        if 'return last[0], last[1], last[2]' in l:
            si = i + 1
            break
    if si is None:
        print('FAIL: cannot find _wait_visible tail')
        return 1
    # 跳过空行，抓到残段起点
    k = si
    while k < len(lines) and lines[k].strip() == '':
        k += 1
    st = k
    # 残段一直延续到 "return d"
    while k < len(lines) and lines[k].strip() != 'return d':
        k += 1
    if k >= len(lines):
        print('FAIL: cannot find orphan return d')
        return 1
    print('remove orphan tail L%d~L%d (%d lines):' % (st + 1, k + 1, k - st + 1))
    for j in range(st, k + 1):
        print('   ', repr(lines[j][:70]))
    del lines[st:k + 1]

    # ② 恢复 _settle 的结尾（在 `                        return d` 之后补）
    #    找 _settle 里第一处 "                        return d"（缩进 24）
    for i, l in enumerate(lines):
        if l == ' ' * 24 + 'return d':
            ins = [
                '                else:',
                '                    same = 0',
                '                prev = pv',
                '            time.sleep(0.15)',
                '        return d',
            ]
            lines[i:i + 1] = ins
            print('restored _settle tail at L%d' % (i + 1))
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