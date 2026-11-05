#!/usr/bin/env python3
"""从 wf16 日志里精确抽取「第 4 项 交互五项」的失败判据行。

## 为什么需要
日志里混着整个 ship_meta JSON（上万行），`Select-String` 被它淹没。
本脚本按行扫，跳过超长行（>300 字符，那是 JSON/序列化内容），只留判据行。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\.diag\wf16_run42.log'


def main():
    lines = open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('抽取「4 交互五项」段（跳过超长 JSON 行）')
    print('=' * 88)

    # 找该段起止：从 `#### 4 交互五项` 到 `#### 5`
    start = end = None
    for i, l in enumerate(lines):
        if '#### 4 交互五项' in l and start is None:
            start = i
        elif start is not None and ('#### 5' in l):
            end = i
            break
    if start is None:
        print('未找到该段')
        return 1
    end = end or len(lines)

    n_skip = 0
    for i in range(start, min(end, start + 400)):
        l = lines[i].rstrip()
        if len(l) > 300:
            n_skip += 1
            continue
        if not l.strip():
            continue
        print(f'{i+1:6} | {l[:200]}')

    print()
    print(f'（跳过长行 {n_skip} 行）')
    print()
    print('=' * 88)
    print('全日志里的判据行（❌ / FAIL / 未过）')
    print('=' * 88)
    for i, l in enumerate(lines):
        s = l.strip()
        if len(s) > 300:
            continue
        if re.search(r'❌|\[FAIL\]|未过|判据未过|✗', s):
            print(f'{i+1:6} | {s[:200]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
