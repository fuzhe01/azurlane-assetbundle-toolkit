#!/usr/bin/env python3
"""S468 从 interact_verify 的输出里提取 headClick 失败模型及其判据细节。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\.diag\intv_out.txt'


def main():
    t = io.open(P, encoding='utf-8', errors='ignore').read()
    blocks = re.split(r'=====\s*', t)
    print('共 %d 段' % len(blocks))
    for b in blocks:
        if 'headClick' not in b:
            continue
        name = b.split('\n')[0].strip()[:40]
        okm = re.search(r'"ok":\s*(true|false)', b)
        if not okm:
            continue
        ok = okm.group(1)
        if ok == 'true':
            continue
        print('')
        print('=' * 70)
        print('失败模型: %s' % name)
        print('=' * 70)
        for key in ('wantName', 'candSrc', 'played', 'waited', 'pill', 'noAction'):
            m = re.search(r'"%s":\s*("[^"]*"|true|false|\d+)' % key, b)
            if m:
                print('  %-10s = %s' % (key, m.group(1)))
        # want / cand 数组
        for key in ('cand', 'want'):
            m = re.search(r'"%s":\s*\[(.*?)\]' % key, b, re.S)
            if m:
                print('  %-10s = [%s]' % (key, ' '.join(m.group(1).split())))
        # 该模型的其它失败项
        for l in b.split('\n'):
            if '未通过' in l or '总判定' in l:
                print('  %s' % l.strip()[:100])
    return 0


if __name__ == '__main__':
    sys.exit(main())