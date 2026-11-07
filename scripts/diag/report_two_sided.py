#!/usr/bin/env python3
"""S489 解析 interact_verify 的 headClick 结果（两面断言）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
KEYS = ('ok', 'mode', 'played', 'grpBefore', 'grpAfter', 'costume',
        'costumeValBefore', 'costumeValAfter', 'waited', 'pill')


def grab(b, k):
    m = re.search('"' + k + '":\\s*("[^"]*"|true|false|null|-?[0-9.]+)', b)
    return m.group(1).strip('"') if m else '-'


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else '.diag\\intv_I.txt'
    t = io.open(ROOT + '\\' + path, encoding='utf-8', errors='ignore').read()
    if 'EVALERR' in t:
        i = t.find('EVALERR')
        print('❌ 仍有 EVALERR：')
        print(t[i:i + 400])
        return 1
    blocks = re.split(r'=====\s*', t)
    print('=' * 90)
    print('headClick 两面断言结果')
    print('=' * 90)
    fail = []
    for b in blocks:
        if 'headClick' not in b:
            continue
        nm = b.split('\n')[0].strip()[:18]
        d = {k: grab(b, k) for k in KEYS}
        print('  %-16s ok=%-5s mode=%-16s costume=%-12s v0=%-8s v1=%-8s grp %s -> %s'
              % (nm, d['ok'], d['mode'], d['costume'],
                 d['costumeValBefore'], d['costumeValAfter'],
                 d['grpBefore'], d['grpAfter']))
        if d['ok'] == 'false':
            fail.append(nm)
        # assert 明细
        am = re.search(r'"assert":\\s*\\{(.*?)\\}', b, re.S)
        if am:
            print('        assert: %s' % ' '.join(am.group(1).split())[:110])
    print('')
    print('=' * 90)
    if fail:
        print('⚠️ 失败: %s' % fail)
    else:
        print('✅ 全部通过（两面断言）')
    print('=' * 90)
    return 0 if not fail else 1


if __name__ == '__main__':
    sys.exit(main())