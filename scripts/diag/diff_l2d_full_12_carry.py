"""第5条 - 20【关键】：SIREN 的 carry 表里有没有换台相关参数？

## 为什么这一步是决定性的
SIREN 的 `runtime.js:32` 用 `clips[].carry` 建 `carryPids`，
再与 `statePids` 合成 `preservePids` = **复位豁免全集**。
画廊的 `_writeDefaults` 每帧把非曲线驱动的参数写回默认值 ——
SIREN 用 `preservePids` 豁免这些参数，画廊的豁免集是 `_l2PidsOf()`。

## 判据
若 `idle1` 的 carry 里有 `touch_drag27` / `touch_drag26` / `Param68` / `Param200`，
说明 SIREN **把这些量在动作切换时携带过去**（不归零），
而画室的豁免逻辑可能没覆盖它们 ⇒ 这就是「画廊缺什么」的答案。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', 'feiteliekaer_4')
GV = os.path.join(ROOT, 'Output', 'gallery_v2')

KEY = 'feiteliekaer_4'
WATCH = ['touch_drag27', 'touch_drag26', 'touch_drag23', 'touch_drag24',
         'Param68', 'Param200', 'Param20', 'Param39', 'Param53', 'Param105']


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


print('=== SIREN interaction.json 的 carry 表 ===')
sir_i = load(os.path.join(SIR, f'{KEY}.interaction.json')) or {}
clips = sir_i.get('clips') or {}
print(f'clips: {len(clips)}')

# idle1 / idle2 / idle3 / idle5 / idle6 / idle8 的 carry
print()
print('--- 关键 clip 的 carry 里有没有换台参数 ---')
for g in ('idle1', 'idle2', 'idle3', 'idle5', 'idle6', 'idle8',
          'touch_idle1', 'touch_idle8', 'touch_idle43'):
    c = (clips.get(g) or {}).get('carry') or {}
    if not c:
        print(f'  {g:16s} 无 carry')
        continue
    hit = {k: c[k] for k in WATCH if k in c}
    print(f'  {g:16s} carry {len(c)} 项' + (f'  ★换台相关: {hit}' if hit else ''))

# 全 clip 扫
print()
print('--- 全 110 个 clip 里，换台参数出现在多少个的 carry 中 ---')
from collections import Counter
cnt = Counter()
for g, v in clips.items():
    c = (v or {}).get('carry') or {}
    for w in WATCH:
        if w in c:
            cnt[w] += 1
for w in WATCH:
    print(f'  {w:16s} 出现在 {cnt[w]:3d} / {len(clips)} 个 clip 的 carry')

print()
print('=== 画廊侧：anim_state.json 有没有同样的 carry（或等价物）===')
anim = (load(os.path.join(GV, 'anim_state.json')) or {}).get(KEY) or {}
print(f'  anim_state[{KEY}] 顶层键: {sorted(anim.keys())}')
states = anim.get('states') or {}
print(f'  states: {len(states)} (类型 {type(states).__name__})')
if isinstance(states, list) and states:
    print(f'  样例 states[0]: {json.dumps(states[0], ensure_ascii=False)[:300]}')
elif isinstance(states, dict) and states:
    k0 = next(iter(states))
    print(f'  样例 states[{k0!r}]: {json.dumps(states[k0], ensure_ascii=False)[:300]}')

# 找 carry 或类似
for k in ('carry', 'carries', 'preserve', 'preservePids', 'save_parameter'):
    if k in anim:
        print(f'  ★ 有 {k}: {json.dumps(anim[k], ensure_ascii=False)[:200]}')

print()
print('=== 画廊 motion_curve_sets 里首尾值（等价 carry 的来源）===')
mcs = (load(os.path.join(GV, 'motion_curve_sets.json')) or {}).get(KEY) or {}
print(f'  motion_curve_sets[{KEY}]: {len(mcs)} 组')
if mcs:
    g0 = next(iter(mcs))
    v0 = mcs[g0]
    print(f'  样例 [{g0}]: {json.dumps(v0, ensure_ascii=False)[:280]}')