#!/usr/bin/env python3
"""S587 确认「通道 1 的发送位置是否在 startMotion 之后」+ 加 _groupOk 前提。

## 审核的两条要求
```
① 通道 1 必须加 `_groupOk` 前提（组存在于 motion definitions）
   ⇒ 真源 `uv1(...)`（动作名合法）才发；`elseif slot13` 只 applyActiveData 不发
② 通道 1 必须在 **startMotion 之后**发
   ⇒ 真源是「触发成功（已 applyActiveData）」之后才 onListenerHandle
   ⇒ 若在 startMotion 之前 ⇒ listener 写的值被动作曲线覆盖
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S587 startMotion 调用点 vs 通道 1 发送点（行号对比）')
    print('=' * 92)
    sm = []
    for i, l in enumerate(lines):
        if '_origStartMotion' in l or ('startMotion' in l and '=>' in l) \
                or '.startMotion(' in l:
            sm.append((i + 1, l.strip()[:96]))
    print('  startMotion 相关行:')
    for ln, s in sm[:10]:
        print('    L%-6d %s' % (ln, s))

    print('\n  通道 1 发送点:')
    for i, l in enumerate(lines):
        if '_listenerApplyFor(1,' in l:
            print('    L%-6d %s' % (i + 1, l.strip()[:96]))

    print('\n  play() 定义:')
    for i, l in enumerate(lines):
        if 'const play=(g,pr)=>' in l:
            print('    L%-6d %s' % (i + 1, l.strip()[:96]))

    print('\n  play 内的组存在性检查（defs）:')
    for i, l in enumerate(lines):
        if 'motionManager.definitions' in l or ('defs' in l and 'definitions' in l):
            print('    L%-6d %s' % (i + 1, l.strip()[:96]))

    print('\n' + '=' * 92)
    print('⇒ 若 startMotion 行号 < 通道1 行号 ⇒ 在之后（正确）')
    print('=' * 92)
    return 0


if __name__ == '__main__':
    sys.exit(main())