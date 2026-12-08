"""确认 Param68 是否被当前 motion 曲线驱动（这是清值的真正原因）。

## 已知
· `_l2PidsOf` 已含 Param68（281 个）
· `__l2WdvExempt = 282` ⇒ `_writeDefaults` 已豁免
· 同一次 ev 内 set 30 → 读 30 → update 后仍 30
· 等 1.2 秒后 → 0

## 假设
当前播放的动作（idle1 或 touch_idle*）的 motion3 **有 Param68 曲线**，
曲线每帧写自己的值（可能是 0）⇒ 覆盖我们的写入。

## 判据
1. 读当前 playing 的动作组名
2. 读该组的 motion3 文件里有没有 Param68 曲线
3. 若曲线存在且值是 0 ⇒ 是曲线清的，不是复位逻辑
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')
MOT = os.path.join(L2D, 'motion')

print('=== 1. 每个动作组里 Param68 曲线的首末值 ===')
files = sorted(glob.glob(os.path.join(MOT, '*.motion3.json')))
print(f'motion3: {len(files)}')
print()
print(f'{"组名":22s} {"有Param68":10s} 首值 → 末值')
print('-' * 60)
has68 = []
for p in files:
    g = os.path.basename(p).replace('.motion3.json', '')
    try:
        j = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        continue
    seg = None
    for cu in (j.get('Curves') or []):
        if cu.get('Target') == 'Parameter' and cu.get('Id') == 'Param68':
            seg = cu.get('Segments')
            break
    if seg is None:
        continue
    has68.append(g)
    # Segments: [v0, t1, v1, t2, v2, ...]（线性段）或 [v0, t, v, ...] 混合
    vals = [seg[i] for i in range(0, len(seg), 2) if i < len(seg)]
    first = vals[0] if vals else None
    last = vals[-1] if vals else None
    print(f'{g:22s} {"是":10s} {first} → {last}')

print()
print(f'=== 有 Param68 曲线的组: {len(has68)} / {len(files)} ===')
print(f'  {sorted(has68)}')

print()
print('=== 2. idle1 的 Param68 曲线（用户说 main 在 idle1）===')
p = os.path.join(MOT, 'idle1.motion3.json')
if os.path.isfile(p):
    j = json.load(io.open(p, encoding='utf-8'))
    for cu in (j.get('Curves') or []):
        if cu.get('Target') == 'Parameter' and cu.get('Id') == 'Param68':
            print(f'  idle1 Param68 Segments: {cu.get("Segments")}')
            break
    else:
        print('  idle1 里没有 Param68 曲线')

print()
print('=== 结论 ===')
if has68:
    print(f'  Param68 被 {len(has68)} 个动作组用曲线驱动')
    print('  ⇒ 播放这些动作时，曲线每帧写自己的值，覆盖外部写入')
    print('  ⇒ 这不是复位逻辑的问题，是 **动作曲线本身就把 Param68 定住了**')
    print('  ⇒ 若要让 p 驱动画面，必须在「曲线之外的层」改 Param68，')
    print('    或者用「曲线没覆盖 Param68」的动作组')
else:
    print('  没有任何动作组驱动 Param68 ⇒ 清值来自别的机制')