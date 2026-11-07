#!/usr/bin/env python3
"""S509 定位差异：`probe_835` 能到 0，`verify_heart` 停在 10.75。

## 差异（已知）
```
probe_835_motion.py       ：进页面 → 等就绪 → **立刻播 touch_idle24** → 5.1s 到 0 ✅
verify_heart_not_pinned.py：跑完 ①②③（播 touch_idle11、等 2.5s、等稳定）
                            → 再播 touch_idle24 → 停在 10.75 不复位 ❌
⇒ 差别是「**之前播过 touch_idle11**」
```

## 待验假设
```
H-A `touch_idle11` 之后 pin 留在某个状态，使 `touch_idle24` 的复位失效
     ⇒ 但实测 `pin=0`（不是 pin 问题）
H-B `touch_idle11` 的 clip 还没播完（Duration=12.5）就播了 `touch_idle24`
     ⇒ 两个 clip 叠加 / 后者被前者压制
     ⇒ **这个最可能**：`touch_idle11` Duration=**12.5s**，
        而 verify_heart 在 ③ 只等了「回待机 + 2.5s」，**远小于 12.5s**
```

## 判据
```
在 verify_heart 里量：播 touch_idle11 之后到播 touch_idle24 之间的**实际间隔**
⇒ 若 < 12.5s ⇒ H-B 成立（前一条 clip 未播完）
⇒ 这正是"固定 sleep 不够长"的又一个变体：**前面那条 clip 没播完**
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    print('=' * 78)
    print('S509 两条 clip 的 Duration 与 verify_heart 的等待窗口')
    print('=' * 78)

    mdir = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'motion')
    for name in ('touch_idle11', 'touch_idle24', 'idle'):
        p = os.path.join(mdir, name + '.motion3.json')
        if os.path.isfile(p):
            j = json.load(open(p, encoding='utf-8'))
            meta = j.get('Meta') or {}
            print('  %-14s Duration = %s' % (name, meta.get('Duration')))
        else:
            print('  %-14s 不存在' % name)

    print('')
    src = io.open(os.path.join(ROOT, 'scripts', 'diag',
                               'verify_heart_not_pinned.py'),
                  encoding='utf-8', errors='ignore').read()
    print('[verify_heart 的等待时序]')
    import re
    for i, l in enumerate(src.split('\n'), 1):
        if ('sleep(' in l or '_settle()' in l or '__l2play' in l
                or 'wait' in l.lower()) and 'S5' not in l:
            print('  L%-5d %s' % (i, l.strip()[:90]))
    print('')
    print('=' * 78)
    print('⇒ 若 touch_idle11 Duration=12.5 而 ③ 只等 2.5s ⇒ **H-B：前条 clip 未播完**')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())