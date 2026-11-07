#!/usr/bin/env python3
"""S474b 分析修探针后的 headClick 结果（A/B/C 三组对照）。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def scan(path):
    try:
        t = io.open(ROOT + '\\' + path, encoding='utf-8', errors='ignore').read()
    except Exception:
        return None
    blocks = re.split(r'=====\s*', t)
    out = {}
    for b in blocks:
        if 'headClick' not in b:
            continue
        name = b.split('\n')[0].strip()[:20]
        d = {}
        for k in ('ok', 'played', 'waited', 'areaSrc', 'pointSrc', 'wantName'):
            m = re.search('"' + k + '":\\s*("[^"]*"|true|false|\\d+)', b)
            d[k] = m.group(1).strip('"') if m else '?'
        out[name] = d
    return out


def main():
    files = [('.diag\\intv_out.txt', 'A 原探针(含S461)'),
             ('.diag\\intv_B.txt', 'B 原探针(无S461)'),
             ('.diag\\intv_C.txt', 'C 修后探针')]
    res = {}
    for f, label in files:
        r = scan(f)
        if r is None:
            print('%s: 读不到' % label)
            continue
        res[label] = r
        print('=' * 78)
        print(label)
        print('=' * 78)
        for k, v in r.items():
            print('  %-16s ok=%-6s played=%-14s waited=%-6s areaSrc=%-20s pointSrc=%s'
                  % (k, v['ok'], v['played'], v['waited'],
                     v['areaSrc'], v['pointSrc']))
        bad = [k for k, v in r.items() if v['ok'] == 'false']
        print('  ⇒ 失败: %s' % (bad or '无'))
        print('')

    print('=' * 78)
    c = res.get('C 修后探针') or {}
    badc = [k for k, v in c.items() if v['ok'] == 'false']
    if c and not badc:
        print('✅ C 组全过 ⇒ 探针修法正确（原 FAIL 是探针假红）')
    elif c:
        print('⚠️ C 组仍有失败: %s' % badc)
    else:
        print('⚠️ C 组无数据')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())