# S397b delete the misplaced sys.path.insert + import cdp_wait at L22-23
# (line 32 already has the correct sys.path.insert, verify_heart uses cdp_wait via that path)
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找到 docstring 结束行（以单个 """ 结尾的那一行）
    doc_end = None
    for i, l in enumerate(lines):
        if i > 0 and l.strip() == chr(34) * 3:
            doc_end = i
            break
    if doc_end is None:
        print('FAIL: cannot find docstring end')
        return 1
    # 紧跟其后应是 sys.path.insert / import cdp_wait（错位的那两行）
    a = doc_end + 1
    removed = []
    if a < len(lines) and lines[a].startswith('sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))'):
        removed.append(lines[a])
        del lines[a]
    if a < len(lines) and lines[a].strip() == 'import cdp_wait':
        removed.append(lines[a])
        del lines[a]
    if not removed:
        print('nothing to remove')
        return 0
    print('removed %d misplaced lines right after docstring:' % len(removed))
    for r in removed:
        print('   ', r)

    # 在正确的 sys.path.insert 段之后补 import cdp_wait
    for i, l in enumerate(lines):
        if l.startswith("sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))"):
            lines.insert(i + 1, 'import cdp_wait')
            print('inserted import cdp_wait after line %d' % (i + 1))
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