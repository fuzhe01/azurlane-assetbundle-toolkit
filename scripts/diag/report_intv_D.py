#!/usr/bin/env python3
"""S476b 解析 D 组（新判据）的 headClick 结果。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
KEYS = ('ok', 'played', 'waited', 'mode', 'note', 'pill', 'wantName')


def grab(b, k):
    m = re.search('"' + k + '":\\s*("[^"]*"|true|false|\\d+)', b)
    return m.group(1).strip('"') if m else '-'


def main():
    p = ROOT + '\\.diag\\intv_D.txt'
    t = io.open(p, encoding='utf-8', errors='ignore').read()
    if 'EVALERR' in t:
        i = t.find('EVALERR')
        print('!! 仍有 EVALERR，上下文：')
        print(t[max(0, i - 150):i + 300])
        return 1
    blocks = re.split(r'=====\s*', t)
    print('=' * 76)
    print('S476b D 组（新判据：装扮优先两面断言）')
    print('=' * 76)
    fail = []
    for b in blocks:
        if 'headClick' not in b:
            continue
        nm = b.split('\n')[0].strip()[:18]
        d = {k: grab(b, k) for k in KEYS}
        print('  %-16s ok=%-6s mode=%-16s played=%-14s waited=%s'
              % (nm, d['ok'], d['mode'], d['played'], d['waited']))
        if d['note'] != '-':
            print('        note: %s' % d['note'])
        if d['pill'] != '-':
            print('        pill: %s' % d['pill'][:70])
        if d['ok'] == 'false':
            fail.append(nm)
    print('')
    print('=' * 76)
    if fail:
        print('⚠️ 仍失败: %s' % fail)
    else:
        print('✅ 全部通过（新判据）')
    print('=' * 76)
    return 0 if not fail else 1


if __name__ == '__main__':
    sys.exit(main())