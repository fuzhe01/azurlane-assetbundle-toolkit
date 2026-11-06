# S450 the tightened window lost 4 legitimate writes:
#   L6739/6741  `pins[it.id]=x` - bare `pins[` (no underscore) is still the pin layer
#   L8342       the paramExec commit write - its markers (范围夹紧 / 写入瞬间采样) are
#              within 12 lines but I gated commit on `'commit' in ctx` only
#   L10519      `cm.setParameterValueById` - costume toggle path (`cm` is the costume model)
# Fix: extend the near-window pin pattern to `pins\[`, add `cm\.` to the pins-layer
# family, and detect the commit write by its structural markers as well.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S450' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    n = 0

    # ① commit 判据加结构标记（同一行/紧邻 12 行内出现范围夹紧或写入瞬间）
    for i, l in enumerate(lines):
        if "if in_pe and 'commit' in ctx:" in l:
            lines[i] = ("    if in_pe and ('commit' in ctx or '范围夹紧' in ctx"
                        " or '写入瞬间' in ctx):")
            n += 1
            print('commit detection widened (structural markers)')
            break

    # ② pins 族加 `pins\[` 与 `cm\.`
    for i, l in enumerate(lines):
        if "if re.search(r'\\\\bc2\\\\.|\\\\bcore2\\\\.', near):" in l:
            lines[i] = ("    if re.search(r'\\\\bc2\\\\.|\\\\bcore2\\\\.|\\\\bcm\\\\.|pins\\\\[', near):"
                        "   # S450 pins[ and cm. are the same costume layers")
            n += 1
            print('pins family widened (pins[ and cm.)')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('changed %d rule(s)' % n)
    return 0 if n else 1


if __name__ == '__main__':
    _sys.exit(main())