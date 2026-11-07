#!/usr/bin/env python3
"""S593 对比 WF-16 v10（修复前全绿）与 v12（修复后）第 9/15 步的读数。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit\.diag'


def grab(fn, tag):
    p = ROOT + '\\' + fn
    try:
        t = io.open(p, encoding='utf-8', errors='ignore').read()
    except OSError:
        print('%s: 缺文件' % tag)
        return
    print('=' * 80)
    print(tag)
    print('=' * 80)
    # 第 9 步
    m = re.search(r'touch_idle11 后: max opacity = (\d+)\s+param\(ButtHeart1\)=([\d.]+)', t)
    if m:
        print('  第9步 触发后: opacity=%s param=%s' % (m.group(1), m.group(2)))
    else:
        print('  第9步: 未匹配')
    # 第 15 步的样本行
    for mm in re.finditer(r'touch_idle11 \+(\d+\.\d+)s\s+\{"v": ([\d.]+), "pin": (\w+|\d+), "cur": "([^"]+)"', t):
        print('  第15步 +%ss: v=%s pin=%s cur=%s' % (mm.group(1), mm.group(2),
                                                    mm.group(3), mm.group(4)))
    # 判据结论
    for mm in re.finditer(r'(✅|❌) (播放期间必须出现|基线时 pins 里)', t):
        print('  判据: %s %s' % (mm.group(1), mm.group(2)))
    print('')


def main():
    grab('wf16_v10.txt', 'v10 = 修复前（WF-16 全绿）')
    grab('wf16_v12.txt', 'v12 = 修复后（第9/15 红）')
    return 0


if __name__ == '__main__':
    sys.exit(main())