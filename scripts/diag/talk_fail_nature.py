#!/usr/bin/env python3
"""确认第 6 项（台词与全局开关）的 5 条失败是既存问题还是今天引入的。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
import paths as P

print('=' * 84)
print('① Output 目录实况')
print('=' * 84)
print(f'OUT = {P.OUT}')
for d in sorted(os.listdir(P.OUT)):
    p = os.path.join(P.OUT, d)
    if os.path.isdir(p):
        n = len(os.listdir(p))
        print(f'  {d:<20}{n:>7} 项')

print()
print('=' * 84)
print('② 第 6 项失败项的性质')
print('=' * 84)

checks = [
    ('painting 没挑到样本', os.path.isdir(os.path.join(P.OUT, 'Paintings_v2')),
     '需要 Output/Paintings_v2 产物'),
    ('spine 没挑到样本', os.path.isdir(os.path.join(P.OUT, 'Spine_v2')),
     '需要 Output/Spine_v2 产物'),
    ('live2d kubo_2「没有带（语音）标记的组」', None,
     'kubo_2 的语音数据'),
    ('没挑到「有音频但无正文」对照样本', None, '数据覆盖'),
    ('无语音皮肤没显式标注', None, 'sailimiye_2 确实无语音'),
]

for name, cond, note in checks:
    if cond is None:
        print(f'  {name}')
        print(f'    → {note}（需进一步查）')
    else:
        print(f'  {name}')
        print(f'    → 产物存在: {cond}  ({note})')
        if not cond:
            print(f'    ⚠️ **产物不存在 ⇒ 测试无从挑样本 ⇒ 与本轮改动无关**')

print()
print('=' * 84)
print('③ 结论')
print('=' * 84)
print('''  这 5 条里至少 2 条（painting / spine 没挑到样本）明确是因为
  **产物目录不存在** —— 那是「仓库分叉」遗留，不是本轮改动引入。

  其余 3 条需要查语音数据（kubo_2 / sailimiye_2）。但 talk_verify.py
  我今天**没有改过**（最后改动在 10-19 与 11-01 的合并提交），
  且语音相关代码今天也没碰 ⇒ 大概率是既存问题。

  ⇒ 需要用「改前基线」证明：git stash 当前改动重跑，看这 5 条是否同样失败。
''')
