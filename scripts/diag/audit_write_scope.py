# S441 verify that the "VIOLATION" candidates are actually inside paramExec.commit or
# are explicitly-decided writes (each layer's own priority), NOT bypasses.
# Approach: for each candidate line, walk upward to find the enclosing function/object
# member name, then classify.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

CANDIDATES = [4697, 4959, 4998, 5073, 5335, 6258, 6259, 6739, 6741,
              6996, 7124, 8342, 9752, 9781, 9910, 10155, 10325, 10338,
              10519, 11152, 11270]


def enclosing(lines, ln):
    """往上找最近的函数/对象成员定义，返回 (行号, 名称)。"""
    for k in range(ln - 1, max(ln - 500, 0), -1):
        s = lines[k].strip()
        m = re.match(r'commit\s*[:(]', s)
        if m:
            return (k + 1, 'paramExec.commit')
        m = re.match(r'function\s+(\w+)', s)
        if m:
            return (k + 1, 'fn:' + m.group(1))
        m = re.match(r'const\s+(\w+)\s*=\s*[(\[]', s)
        if m:
            return (k + 1, 'const:' + m.group(1))
        m = re.match(r'(\w+)\s*:\s*function', s)
        if m:
            return (k + 1, 'member:' + m.group(1))
        m = re.match(r'(\w+)\s*:\s*\(', s)
        if m:
            return (k + 1, 'obj:' + m.group(1))
    return (0, '?')


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S441 enclosing scope of each direct-write candidate')
    print('=' * 78)

    commit_hits = 0
    others = []
    for ln in CANDIDATES:
        if ln > len(lines):
            continue
        el, name = enclosing(lines, ln)
        txt = lines[ln - 1].strip()[:70]
        if name == 'paramExec.commit':
            commit_hits += 1
            tag = 'IN-COMMIT'
        else:
            tag = 'OUTSIDE'
            others.append((ln, name, txt))
        print('  L%-6d %-14s %-22s %s' % (ln, tag, name, txt))

    print('')
    print('=' * 78)
    print('IN-COMMIT : %d' % commit_hits)
    print('OUTSIDE   : %d（需逐个给出语义归属）' % len(others))
    print('')
    print('OUTSIDE 明细（按所属函数分组）:')
    import collections
    byfn = collections.defaultdict(list)
    for ln, name, txt in others:
        byfn[name].append((ln, txt))
    for name, rows in sorted(byfn.items(), key=lambda x: -len(x[1])):
        print('  %-24s %d 处' % (name, len(rows)))
        for ln, txt in rows[:3]:
            print('     L%-6d %s' % (ln, txt))
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())