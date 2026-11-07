#!/usr/bin/env python3
"""S500 扫出所有「固定大 sleep 后跟硬断言」的固定时刻采样（审核给的三档判据）。

## 为什么现在做
```
本轮连续在三处踩同一个错：
  · 第15步 心形回落：sleep(11.0) → 偶发红
  · 第19步 初始化 Override：sleep(4.0) → 偶发红
  · 第9步  像素验收：sleep(5.0) → 偶发红（单独跑过、连跑偶发挂）
⇒ 这不是三个独立 bug，是**同一个模式**：固定时刻采样
⇒ 必须一次全扫，而不是发现一个补一个
```

## 三档判据（审核给）
```
① sleep >= 3 秒 + 后跟**硬断言**  ⇒ **必须改**（这就是固定时刻采样）
② sleep >= 3 秒 + 后跟「轮询直到条件」⇒ 可接受（sleep 只是初速）
③ sleep >= 3 秒 且是「建立基线/清空状态」⇒ 可接受（无状态依赖）
```

## 输出
```
每个命中给出：文件:行、秒数、下一行、初判档位
⇒ 人工只需复核「①档」那几条
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

DIAG = r'D:\azurlane-assetbundle-toolkit\scripts\diag'
SLEEP_RE = re.compile(r'time\.sleep\(\s*(\d+(?:\.\d+)?)\s*\)')
ASSERT_HINTS = ('a_.check', 'assert', 'if not ok', 'ok=(', 'ok =',
                'print(f', 'fail', 'FAIL')
POLL_HINTS = ('while ', 'for _ in range', 'wait_until', 'snap_raw',
              'cdp_wait.wait', 'break')


def classify(next_lines, prev_lines):
    """返回 'MUST_FIX' / 'OK_POLL' / 'OK_BASE'"""
    near = '\n'.join(next_lines)
    prev = '\n'.join(prev_lines)
    if any(h in near for h in POLL_HINTS):
        return 'OK_POLL'
    if any(h in prev for h in ('基线', 'baseline', '清空', '复位', '注入',
                               'injected', 'clear')):
        return 'OK_BASE'
    if any(h in near for h in ASSERT_HINTS):
        return 'MUST_FIX'
    return 'UNKNOWN'


def main():
    hits = []
    for f in sorted(os.listdir(DIAG)):
        if not f.endswith('.py'):
            continue
        p = os.path.join(DIAG, f)
        try:
            src = io.open(p, encoding='utf-8', errors='ignore').read()
        except Exception:
            continue
        lines = src.split('\n')
        for i, l in enumerate(lines):
            m = SLEEP_RE.search(l)
            if not m:
                continue
            sec = float(m.group(1))
            if sec < 3:
                continue
            nxt = lines[i + 1:i + 5]
            prv = lines[max(0, i - 4):i]
            cls = classify(nxt, prv)
            hits.append((f, i + 1, sec, cls, l.strip()[:70],
                         (nxt[0].strip()[:70] if nxt else ''),
                         (nxt[1].strip()[:70] if len(nxt) > 1 else '')))
    print('=' * 96)
    print('S500 固定大 sleep 扫描（≥3 秒）共 %d 处' % len(hits))
    print('=' * 96)
    for cls in ('MUST_FIX', 'UNKNOWN', 'OK_POLL', 'OK_BASE'):
        sub = [h for h in hits if h[3] == cls]
        if not sub:
            continue
        tag = {'MUST_FIX': '🔴 必须改（sleep 后跟硬断言）',
               'UNKNOWN': '⚠️ 待人工判',
               'OK_POLL': '✅ 可接受（后面有轮询）',
               'OK_BASE': '✅ 可接受（建立基线/清空）'}[cls]
        print('\n【%s】%d 处' % (tag, len(sub)))
        for f, ln, sec, _, txt, n1, n2 in sub:
            print('  %s:%d  sleep(%s)' % (f, ln, sec))
            print('      | %s' % txt)
            if n1:
                print('      > %s' % n1)
            if n2:
                print('      > %s' % n2)
    print('')
    print('=' * 96)
    mf = len([h for h in hits if h[3] == 'MUST_FIX'])
    un = len([h for h in hits if h[3] == 'UNKNOWN'])
    print('⇒ 必须改: %d 处 / 待人工判: %d 处' % (mf, un))
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())