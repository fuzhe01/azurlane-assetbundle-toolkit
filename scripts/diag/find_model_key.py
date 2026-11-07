#!/usr/bin/env python3
"""S540 查 eval 为什么记录的 model 是 None（spec 里明明有 model）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
PAT = ("'model'", '"model"')


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 84)
    print('S540 eval 里 model 键的用法')
    print('=' * 84)
    for i, l in enumerate(lines, 1):
        if any(p in l for p in PAT):
            print('%5d | %s' % (i, l.strip()[:104]))
    print('')
    print('=' * 84)
    print('⇒ 若记录构造处没写 model，则输出的 model 恒 None')
    print('=' * 84)
    return 0


if __name__ == '__main__':
    sys.exit(main())