# S445 fix remaining 4 unclassified writes in verify_core_whitelist.py:
#  L9720  is a COMMENT/quoted string ("§332 原代码：...") => must be excluded from writes
#  L8342  IS the paramExec commit write (surrounded by range-clamp + "写入瞬间采样"),
#         but the word "commit" does not appear within the 6-line context window
#         => widen the commit detection to the paramExec body + presence of the
#            clamp/sampling markers
#  L9781  is the pins layer (guarded by `drove.has(k) continue` a few lines above)
#         => widen the pins detection window
#  L7124  is a tween short-circuit (`Math.abs(from-to)<1e-6` => jump straight to target)
#         => add that pattern to the tween rule
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S445' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① NOT_A_WRITE 增加「原代码」类注释判据
    for i, l in enumerate(lines):
        if "r'这里在 `setParameterValueById` 之后立刻读'" in l:
            lines.insert(i + 1, "    r'原代码', r'§332 原代码',")
            print('added comment exclusion at L%d' % (i + 2))
            break

    # ② classify: commit 判据放宽
    for i, l in enumerate(lines):
        if "if in_pe and 'commit' in ctx:" in l:
            lines[i] = ("    if in_pe and ('commit' in ctx or '参数范围夹紧' in ctx"
                        " or '写入瞬间' in ctx or 'clamp' in ctx):")
            print('widened commit detection')
            break

    # ③ pins 窗口放宽（在 classify 里按 -- 8 行上下文）
    for i, l in enumerate(lines):
        if "ctx = '\\n'.join(lines[max(0, i - 6):i + 2])" in l:
            lines[i] = "        ctx = '\\n'.join(lines[max(0, i - 12):i + 3])  # S445 wider"
            print('widened context window to 12 lines')
            break

    # ④ tween 增加 from-to 短路模式
    for i, l in enumerate(lines):
        if "if re.search(r'l2dRevert|t\\.from|del\\s*\\[', ctx):" in l:
            lines[i] = ("    if re.search(r'l2dRevert|t\\.from|del\\s*\\[|from-to', ctx):")
            print('added from-to tween pattern')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())