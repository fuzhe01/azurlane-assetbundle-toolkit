# S444 fix the false-negative in verify_core_whitelist.py: `r'^\s*/*'` is a broken
# regex (it becomes `^\s*` + `/*` zero-or-more, which matches EVERY line, so every real
# write was classified as "not a write" => total 0 => a fake PASS).
# Verified: the first run reported "真实写入点分类（共 0）" and still exited 0.
# Lesson: a whitelist audit that finds ZERO writes is itself suspect — the file has
# dozens of setParameterValueById calls, so "0 real writes" must be a scanner bug.
# Fix: use escaped literal comment patterns and add a self-test asserting the scanner
# finds at least one write (known anchor: the paramExec.commit site).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'

OLD = """NOT_A_WRITE = [
    r'^\\s*\\*', r'^\\s*//', r'^\\s*/*', r'^\\s*\\)', r'^\\s*⇒',"""
NEW = """NOT_A_WRITE = [
    # S444 escaped literals: the old `r'^\\s*/*'` was a broken pattern that matched every
    # line (`/` followed by `*` quantifier), so every real write was skipped => 0 hits.
    r'^\\s*\\*+ ', r'^\\s*//', r'^\\s*/\\*', r'^\\s*\\)', r'^\\s*⇒',"""
SELFTEST = '''
    # S444 self-test: the scanner MUST find real writes; "0 writes" is impossible in
    # this file (it has dozens of setParameterValueById calls). Guard against a broken
    # regex silently reporting a fake PASS.
    if sum(counts.values()) == 0:
        print('')
        print('=' * 78)
        print('❌ 扫描器自检失败：真实写入点 0 处 —— 本文件不可能没有写入，'
              '这是正则/判据坏了，结论作废')
        print('=' * 78)
        return 2
'''


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S444' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text: 
        # 兼容实际存盘形态（可能已被转义）
        import re
        m = re.search(r"NOT_A_WRITE = \[\n\s+r'\\s\*\\s\*\*',", text)
        if not m:
            print('FAIL: cannot locate NOT_A_WRITE block')
            return 1
    # 直接按行替换第一行注释符模式
    lines = text.replace('\r\n', '\n').split('\n')
    fixed = 0
    for i, l in enumerate(lines):
        if "r'^\\s*/*'" in l:
            lines[i] = l.replace("r'^\\s*/*'", "r'^\\s*/\\*'")
            fixed += 1
            print('fixed broken pattern at L%d' % (i + 1))
    if not fixed:
        print('WARN: broken pattern line not found (maybe already fixed)')

    # 在 exit 0 之前插入自检
    for i, l in enumerate(lines):
        if l.strip().startswith("print('✅ 白名单外直写点"):
            lines[i:i] = SELFTEST.split('\n')[1:-1]
            print('inserted self-test before PASS message')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())