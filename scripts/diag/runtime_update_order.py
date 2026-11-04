#!/usr/bin/env python3
"""查 pixi-live2d-display 的更新顺序：动作曲线 vs beforeModelUpdate 钩子。

## 为什么必须查
`beforeModelUpdate` 钩子跑在**什么位置**，决定我们的写入会不会被动作曲线覆盖：

- 若顺序是 `motion.update() → emit('beforeModelUpdate') → coreModel.update()`
  ⇒ 我们的写入**后于**动作曲线 ⇒ 应当生效（除非 core 内部再钳/再写）
- 若顺序是 `emit('beforeModelUpdate') → motion.update() → coreModel.update()`
  ⇒ 动作曲线**后于**我们的写入 ⇒ 被覆盖

**这是全局性问题**：不只是 `revert_idle_index`，所有经 `paramExec` 的写入都受它影响。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\vendor\live2d\pixi-live2d-display-cubism4-patched.js'
s = open(P, encoding='utf-8', errors='ignore').read()
n_lines = s.count('\n') + 1

print('=' * 92)
print(f'pixi-live2d-display 更新顺序（文件 {n_lines} 行）')
print('=' * 92)

# 找 internalModel.update 的定义体
for m in re.finditer(r'update\s*\([^)]*\)\s*\{', s):
    start = m.start()
    ln = s.count('\n', 0, start) + 1
    seg = s[start:start + 900].replace('\n', ' ')
    if 'emit' in seg or 'motionManager' in seg:
        print(f'\n--- 候选 update 在 L{ln} ---')
        print(seg[:700])
        print()

print()
print('=' * 92)
print('关键片段：含 beforeModelUpdate 的上下文')
print('=' * 92)
for m in re.finditer('beforeModelUpdate', s):
    start = m.start()
    ln = s.count('\n', 0, start) + 1
    seg = s[max(0, start - 700):start + 320].replace('\n', ' ')
    print(f'\n--- L{ln} ---')
    print(seg)
    print()
