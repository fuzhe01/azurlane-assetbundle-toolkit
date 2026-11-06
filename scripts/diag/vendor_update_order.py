#!/usr/bin/env python3
"""核实 vendor 的**完整每帧顺序** —— 这是阶段 1 的立论基础。

## 待证的命题（不成立则阶段 1 整个作废）
```
命题 A：`beforeModelUpdate` 之后有 `model.update()`，然后 `loadParameters()`
命题 B：`loadParameters()` 会把参数恢复成 `saveParameters()` 的快照
       ⇒ 我们在 beforeModelUpdate 写的值被覆回 ⇒ 那道门读 core 无效
命题 C：`afterMotionUpdate` 在 `saveParameters()` 之前还是之后？
       ⇒ 决定阶段 1.1 的落点选 afterMotionUpdate 是否可行
```

## 判据
```
① 从 vendor 源码里抽出 update() 主流程的**逐行顺序**
② 定位 5 个关键点：beforeMotionUpdate / afterMotionUpdate / saveParameters /
   beforeModelUpdate / model.update / loadParameters
③ 输出它们的**相对先后**（不能只打印存在性）
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
VENDOR = os.path.join(ROOT, 'gallery_src', 'vendor', 'live2d',
                      'pixi-live2d-display-cubism4-patched.js')


def main():
    if not os.path.isfile(VENDOR):
        print(f'✗ 缺 {VENDOR}')
        return 1
    t = open(VENDOR, encoding='utf-8', errors='ignore').read()
    print(f'vendor {len(t)/1024:.0f} KB')

    KEYS = [
        ('beforeMotionUpdate', '"beforeMotionUpdate"'),
        ('motionManager.update', 'motionManager.update'),
        ('afterMotionUpdate', '"afterMotionUpdate"'),
        ('saveParameters()', 'saveParameters()'),
        ('beforeModelUpdate', '"beforeModelUpdate"'),
        ('model.update()', 'model.update()'),
        ('loadParameters()', 'model.loadParameters()'),
        ('expression.update', 'expressionManager.update'),
        ('eyeBlink.update', 'eyeBlink'),
        ('physics', 'physics'),
        ('pose', 'pose'),
    ]

    print('\n【① 关键点的出现位置（字符偏移）】')
    pos = {}
    for label, pat in KEYS:
        i = t.find(pat)
        pos[label] = i
        print(f'  {label:<24} {"@" + str(i) if i > 0 else "未找到"}')

    # ② 抽出「update() 主流程」那一段
    print('\n【② update() 主流程原文（包含 beforeModelUpdate 的那一段）】')
    i = t.find('"beforeModelUpdate"')
    if i < 0:
        print('  ✗ 找不到 beforeModelUpdate')
        return 1
    # 向前找到函数开始，向后到函数结束（取 4000 字符）
    seg = t[max(0, i - 3000):i + 800]
    # 把它按语句切分，只保留含关键字的行
    print('  --- 该段内所有关键语句（按出现顺序）---')
    found = []
    for m in re.finditer(r'([^;{}\n]{10,140}\(.*?\)|emit\(["\'](\w+)["\'])', seg):
        s = m.group(0).strip()
        if any(k in s for k in ('emit', 'updateParameters', 'Parameters(', 'model.update',
                                'physics', 'pose', 'expression', 'eyeBlink', 'breath',
                                'focus', 'motionManager')):
            found.append((m.start(), s[:120]))
    for off, s in found[-40:]:
        print(f'    {s}')

    # ③ 判顺序
    print('\n【③ 判读：相对先后】')
    ordered = [(k, v) for k, v in pos.items() if v > 0]
    ordered.sort(key=lambda x: x[1])
    for k, v in ordered:
        print(f'  {v:>8}  {k}')

    print('\n【④ 结论】')
    if pos.get('beforeModelUpdate', -1) > 0 and pos.get('model.update()', -1) > 0:
        if pos['beforeModelUpdate'] < pos['model.update()']:
            print('  ✅ beforeModelUpdate 在 model.update() 之前（我们的写入会被渲染读到）')
        else:
            print('  ❌ beforeModelUpdate 在 model.update() 之后（我们的写入晚一帧）')
    if pos.get('loadParameters()', -1) > 0 and pos.get('model.update()', -1) > 0:
        if pos['model.update()'] < pos['loadParameters()']:
            print('  ✅ loadParameters 在 model.update() 之后 ⇒ **帧末覆回快照**（命题 A+B 成立）')
        else:
            print('  ❌ loadParameters 在 update 之前')
    if pos.get('saveParameters()', -1) > 0 and pos.get('afterMotionUpdate', -1) > 0:
        if pos['afterMotionUpdate'] < pos['saveParameters()']:
            print('  ⚠️ afterMotionUpdate 在 saveParameters **之前**')
            print('     ⇒ 在 afterMotionUpdate 写 = 会被紧接着的 saveParameters 存进快照（可能可行）')
        else:
            print('  ⚠️ afterMotionUpdate 在 saveParameters **之后**')
            print('     ⇒ 在 afterMotionUpdate 写 = 不进快照 ⇒ 帧末 loadParameters 会把它覆回')
    return 0


if __name__ == '__main__':
    sys.exit(main())
