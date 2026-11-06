# S396b remove the leftover tail lines (253-260) of the old inline wait loop
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 从第一处孤立 `break`（前一行是 s1 = {...}）开始，删除到下个空行之前
    si = None
    for i, l in enumerate(lines):
        if l.strip() == 'break' and i > 0 and 's1 = {' in lines[i - 1]:
            si = i
            break
    if si is None:
        print('FAIL: cannot find orphan break')
        return 1
    ei = si
    while ei < len(lines) and lines[ei].strip() != '':
        ei += 1
    print('delete L%d~L%d (%d lines):' % (si + 1, ei, ei - si))
    for k in range(si, ei):
        print('   ', repr(lines[k][:80]))
    del lines[si:ei]

    # 也要删掉紧随其后的空的 if settled is None 块（因为 helper 已处理超时）
    for i, l in enumerate(lines):
        if l.strip().startswith('if settled is None:'):
            j = i + 1
            while j < len(lines) and (lines[j].startswith('        ') or lines[j].strip() == ''):
                if lines[j].strip() == '':
                    break
                j += 1
            print('delete stale block L%d~L%d' % (i + 1, j))
            del lines[i:j]
            break

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())