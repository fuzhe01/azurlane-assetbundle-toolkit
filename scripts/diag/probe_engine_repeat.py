"""查 Cubism 引擎 doUpdateParameters 对 repeat 参数的处理（是否 wrap）。

## 关键
moc3_param_ranges 说 touch_drag27 repeat=true。
若引擎对 repeat 参数做 wrap（4→1），那 d27=4 画面应是第 2 格（1-2-3-1-2-3 成立）。
但实测 core 读回 3 ⇒ 引擎在 clamp 而不是 wrap。

## 验证
读引擎源码里 repeat 相关逻辑，并实测引擎对越界值的最终处理。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 找 vendor 的 live2dcubismcore 或 pixi-live2d-display
cands = []
for base in ('gallery_src', 'Output/gallery_v2'):
    for root, dirs, files in os.walk(os.path.join(ROOT, base)):
        for f in files:
            if 'cubismcore' in f.lower() or 'live2dcubism' in f.lower():
                cands.append(os.path.join(root, f))
        if root.count(os.sep) - os.path.join(ROOT, base).count(os.sep) > 3:
            dirs[:] = []
print('cubism 文件:')
for c in cands[:8]:
    print('  ', os.path.relpath(c, ROOT), os.path.getsize(c))

# 找 repeat / isRepeat 在 vendor 里的用法
print()
print('=== vendor 里 repeat 相关 ===')
for c in cands:
    if not c.endswith('.js'):
        continue
    try:
        txt = io.open(c, encoding='utf-8', errors='replace').read()
    except Exception:
        continue
    for m in re.finditer(r'.{60}repeat.{80}', txt, re.I):
        s = m.group(0).replace('\n', ' ')
        print('  ', os.path.basename(c), ':', s[:150])
        break