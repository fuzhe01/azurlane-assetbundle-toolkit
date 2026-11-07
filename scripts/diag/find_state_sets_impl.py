#!/usr/bin/env python3
"""S559 查产品中 state_sets 的**非注释**实现（作为 change 实现的参照）。

## 已确认的事实
```
① listener_data 在产品里**零个非注释引用** ⇒ change 路径**未实现**
② listenerChange / onListener 全部是注释
③ 那 17 条 PASS 靠的是 state_sets（产品已实现），不是 change
④ 那 3 条 FAIL + 9 条 CONFOUNDED 全部依赖 change ⇒ 产品没写
```

## 本脚本
找出 state_sets 的非注释实现位置，作为新增 change 路径的挂载点参照。
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S559 state_sets 的**非注释**实现')
    print('=' * 88)
    n = 0
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith('//') or s.startswith('*') or s.startswith('/*') or s.startswith('`'):
            continue
        if 'state_sets' in l or 'stateSets' in l:
            print('L%-6d %s' % (i + 1, s[:104]))
            n += 1
            if n >= 24:
                break
    print('\n  共 %d 处非注释' % n)

    print('\n' + '=' * 88)
    print('=== 找「进入动作时应用 state_sets」的执行点 ===')
    print('=' * 88)
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith('//') or s.startswith('*') or s.startswith('/*') or s.startswith('`'):
            continue
        if ('captureActionState' in l or '_applyStateSets' in l
                or 'applyState' in l or 'truthState' in l.lower()):
            print('L%-6d %s' % (i + 1, s[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())