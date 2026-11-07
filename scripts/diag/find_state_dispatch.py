#!/usr/bin/env python3
"""S570 在调用侧传 carry：同一 source_row_id 的 state_set 按序连做。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S570' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    lines = t.split('\n')

    print('=' * 84)
    print('S570 调用 run_state_set 的地方')
    print('=' * 84)
    for i, l in enumerate(lines, 1):
        if 'run_state_set' in l:
            print('%5d | %s' % (i, l.strip()[:100]))

    # 找派发点（RUNNERS.get 之后的调用）
    tgt = None
    for i, l in enumerate(lines):
        if 'r = fn(ob, s, idle_set, a.state_wait, a.state_timeout)' in l:
            tgt = i
            break
    if tgt is None:
        for i, l in enumerate(lines):
            if 'state_set' in l and 'fn(ob, s' in l:
                tgt = i
                break
    if tgt is None:
        print('FAIL: 找不到派发点')
        return 1
    print('\n派发点 L%d: %s' % (tgt + 1, lines[tgt].strip()[:100]))
    for k in range(max(0, tgt - 8), min(tgt + 10, len(lines))):
        print('%5d | %s' % (k + 1, lines[k][:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())