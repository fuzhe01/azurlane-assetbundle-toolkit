"""第5条 - 10：`Param15` 到底由谁驱动？—— 这是「画面」链路的最后一环。

## 已确认
· 真源 view/ship/*.lua 里 `Param15` **零命中**
· 真源 ship_l2d.lua 唯一的 `Param15`（L28085）属于 ship_skin_id=102134，与本模型(403143)无关
· moc3 里 `Param15` 驱动 21 个 drawable（vis 互斥），是**画面开关**
· 运行时扫 `touch_drag27`(p) = 0..3 ⇒ `Param15` 恒 0

⇒ 只剩一种可能：**`Param15` 由 motion3 曲线驱动**（前面查过 109 个 motion 都有 Param15 曲线）。

本脚本量化：哪些 motion 把 Param15 设为 0 / 1，以及 idle1 的行为。
若「画面切换」只能通过切 motion 实现，那正确结论是：
  **电视画面由「播哪支 motion」决定，不由 p 决定** —— 这与用户描述的
  「点右箭头画面 1→2→3」在实现路径上完全不同。
"""
import glob
import io
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.environ.get('AL_ROOT') or r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')

# 递归找所有 motion3
files = glob.glob(os.path.join(L2D, '**', '*.motion3.json'), recursive=True)
print(f'motion3 文件: {len(files)}  (目录 {os.path.dirname(files[0]) if files else "?"})')
print()

zero, one, both, none = [], [], [], []
detail = {}
for p in files:
    name = os.path.basename(p).replace('.motion3.json', '')
    try:
        j = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        continue
    seg = None
    for cu in (j.get('Curves') or []):
        if cu.get('Target') == 'Parameter' and cu.get('Id') == 'Param15':
            seg = cu.get('Segments')
            break
    if seg is None:
        none.append(name)
        continue
    vals = [seg[i] for i in range(1, len(seg), 2) if i < len(seg)]
    has0 = any(abs(v) < 1e-9 for v in vals)
    has1 = any(abs(v - 1) < 1e-9 for v in vals)
    detail[name] = (vals, has0, has1)
    if has0 and has1:
        both.append(name)
    elif has1:
        one.append(name)
    elif has0:
        zero.append(name)

print(f'Param15 恒 0（电视关）：{len(zero)}')
print(f'Param15 恒 1（电视开）：{len(one)}')
print(f'两者都有（中间会切）：{len(both)}')
print(f'无 Param15 曲线      ：{len(none)}')
print()
print(f'=== Param15 恒 1 的 motion（播放即开电视，{len(one)} 个）===')
print(' ', sorted(one)[:30])
print()
print(f'=== Param15 两者都有的（播放中会切画面，{len(both)} 个）===')
for n in sorted(both)[:12]:
    vals, _, _ = detail[n]
    print(f'  {n:22s} {vals}')
print()
print(f'=== idle1 的 Param15 ===')
if 'idle1' in detail:
    print(' ', detail['idle1'][0])
else:
    print('  未找到 idle1')
print()
print('=== 结论 ===')
print('  Param15 只由 motion3 曲线驱动 ⇒ 画面切换 = **切 motion**，不是 p 的连续函数。')
print('  用户描述的「点右箭头画面 1→2→3」若真存在，实现上应该是：')
print('    点击 → listener 改 p（或累计值）→ 某层逻辑按 p 选播对应 motion')
print('  而「某层逻辑」在真源 Lua / SIREN / 画廊三方**都没有**。')
