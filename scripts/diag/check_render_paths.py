#!/usr/bin/env python3
"""§388 按审核意见：D5 按「路径级」表述 + 跳过前先证明**代码路径还在**。

## 审核的判据（我接受）
```
WF-16 第 6 步全绿 ≠ D5 达成：
  painting → ⏭️ 环境跳过（**没跑**）
  spine    → ⏭️ 环境跳过（**没跑**）
  live2d   → ✅ 实跑
⇒ 「闸门绿」= 1 实跑 + 2 跳过 ⇒ 不是「三条路径都验过」

⇒ 而且有个真实风险：**将来有人误删 painting 渲染代码，仍然是 ⏭️ 跳过 ⇒ 闸门照样绿**
   ⇒ 这是「降级掩盖真回归」的同一个陷阱
```

## 修法（跳过前先证明代码路径存在）
```
若资产目录缺失 → 允许跳过，但**必须先断言源码里仍有对应渲染函数**
⇒ 这样「跳过」至少证明代码还在，不是「两条路径消失了也看不出来」
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
IDX = ROOT + r'\gallery_src\index.html'
TV = ROOT + r'\scripts\diag\talk_verify.py'


def main():
    # 断言用的源码锚点（每个渲染路径必须有这些函数/标记）
    checks = {
        'painting': ['renderPainting', 'paintSrc', 'mPainting'],
        'spine': ['renderSpine', 'SpineDpr', 'spineSkin'],
    }
    src = io.open(IDX, encoding='utf-8', newline='').read()
    print('=' * 76)
    print('§388 渲染路径源码锚点自检（证明代码没被删）')
    print('=' * 76)
    ok = True
    for path, anchors in checks.items():
        hits = [(a, src.count(a)) for a in anchors]
        good = any(n > 0 for _, n in hits)
        print(f'\n  {path}:')
        for a, n in hits:
            print(f'    {a:20s} {n:>4d} 次  {"✅" if n else "⚠️"}')
        print(f'    ⇒ {"✅ 代码路径存在" if good else "❌ **代码路径疑似被删**"}')
        ok = ok and good

    print('\n' + '=' * 76)
    if ok:
        print('✅ 两条渲染路径的源码锚点都在（跳过仅因资产缺失，非代码消失）')
    else:
        print('❌ 有渲染路径的源码锚点缺失 ⇒ 跳过不能掩盖这个')
    print('=' * 76)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())