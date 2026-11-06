# S448 debug why the injected violation line was not classified as UNCLASSIFIED.
# Test is_real_write + classify directly on the synthetic line.
# NOTE: no triple-quotes inside this file
import sys
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')
_sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')


def main():
    import importlib
    m = importlib.import_module('verify_core_whitelist')

    line = "    try{ core.setParameterValueById('ZZZ_TEST_S447', 1); }catch(e){}"
    print('is_real_write(ZZZ line) =', m.is_real_write(line))
    print('classify =', m.classify('x', line, False))
    print('')
    # 逐条 NOT_A_WRITE 试
    import re
    for pat in m.NOT_A_WRITE:
        if re.search(pat, line):
            print('  MATCHED by NOT_A_WRITE pattern: %r' % pat)
    print('')
    # 逐条 classify 规则试
    tests = [
        ("pins", r'\bc2\.|\bcore2\.|\bpins\b|_pins\b|_pinT|drove\.has'),
        ("look", None),
        ("gyro", None),
        ("react", None),
    ]
    for name, pat in tests:
        if pat and re.search(pat, line):
            print('  classify would match %s' % name)
    print('')
    print('NOTE: classify uses ctx, not the line, for most rules.')
    print('      If ctx passed in the real run contained e.g. "_pins" from a')
    print('      nearby line (12-line window), the injected line gets absorbed')
    print('      into the pins layer => never reported. That is the likely cause.')
    return 0


if __name__ == '__main__':
    _sys.exit(main())