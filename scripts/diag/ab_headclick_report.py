#!/usr/bin/env python3
"""S471b 分析 A/B 两组的 headClick 结果。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def scan(path, label):
    p = ROOT + '\\' + path
    try:
        t = io.open(p, encoding='utf-8', errors='ignore').read()
    except Exception as e:
        print('%s: 读不到 %s' % (label, e))
        return {}
    blocks = re.split(r'=====\s*', t)
    out = {}
    for b in blocks:
        if 'headClick' not in b:
            continue
        name = b.split('\n')[0].strip()[:20]
        okm = re.search(r'"ok":\s*(true|false)', b)
        pm = re.search(r'"played":\s*"([^"]*)"', b)
        wm = re.search(r'"waited":\s*(\d+)', b)
        if okm:
            out[name] = (okm.group(1), pm.group(1) if pm else '?',
                         wm.group(1) if wm else '?')
    return out


def main():
    a = scan('.diag\\intv_out.txt', 'A(有 S461)')
    b = scan('.diag\\intv_B.txt', 'B(无 S461)')
    print('=' * 70)
    print('S471b headClick A/B 对照')
    print('=' * 70)
    print('  A 组（含 §461 初始化 Override）:')
    for k, v in a.items():
        print('     %-16s ok=%-6s played=%-14s waited=%s' % (k, v[0], v[1], v[2]))
    print('  B 组（移除 §461）:')
    for k, v in b.items():
        print('     %-16s ok=%-6s played=%-14s waited=%s' % (k, v[0], v[1], v[2]))

    print('')
    bad_a = [k for k, v in a.items() if v[0] == 'false']
    bad_b = [k for k, v in b.items() if v[0] == 'false']
    print('  A 失败: %s' % (bad_a or '无'))
    print('  B 失败: %s' % (bad_b or '无'))
    print('')
    if set(bad_a) == set(bad_b):
        print('✅ 结论：A/B 失败集**相同** ⇒ headClick 失败与 §461 **无关**（既有问题）')
    else:
        print('⚠️ 结论：A/B 失败集**不同** ⇒ §461 有影响，需进一步查')
        print('   仅 A 失败: %s' % sorted(set(bad_a) - set(bad_b)))
        print('   仅 B 失败: %s' % sorted(set(bad_b) - set(bad_a)))
    print('=' * 70)
    return 0


if __name__ == '__main__':
    sys.exit(main())