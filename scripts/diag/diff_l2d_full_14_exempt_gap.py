"""第5条 - 22【根因验证】：画廊豁免集漏了哪些 SIREN carry 参数。

## 已确认的差异
SIREN:
```js
carryPids = ∪ clip.carry 的参数名          // 含 Param68/200/20/39/53 等
preservePids = statePids ∪ carryPids       // 复位豁免全集
```
画廊 `_l2PidsOf()`:
```js
① 有 listener.change 的行 → 收 r.param
② /^touch_(drag|idle)\d+$/ && drag_direct∈{1,2} && kind!=='circle' → 收 p
```
⇒ **只收 `touch_*` 型 + 带 listener 的参数，非 touch 的 carry 参数全部漏掉。**

## 本脚本判据
1. 从 SIREN 的 110 个 clip.carry 求并集 → 得到 carryPids 全集
2. 从画廊的 ship_l2d_map 按 `_l2PidsOf` 同口径算出画廊豁免集
3. 差集 = 画廊漏掉的参数（这就是「缺什么」的量化答案）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', 'feiteliekaer_4')
GV = os.path.join(ROOT, 'Output', 'gallery_v2')
KEY = 'feiteliekaer_4'


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


# ---- 1. SIREN carryPids 全集 ----
sir_i = load(os.path.join(SIR, f'{KEY}.interaction.json')) or {}
clips = sir_i.get('clips') or {}
carry_all = set()
for g, v in clips.items():
    c = (v or {}).get('carry') or {}
    carry_all |= set(c)
print(f'=== SIREN carryPids 全集: {len(carry_all)} 个参数 ===')

# ---- 2. 画廊豁免集（复刻 _l2PidsOf 口径）----
sm = load(os.path.join(GV, 'ship_l2d_map.json')) or {}
rows = sm.get(KEY)
if isinstance(rows, dict):
    rows = rows.get('rows') or rows.get('entries') or []
rows = rows or []
print(f'=== 画廊 ship_l2d_map[{KEY}]: {len(rows)} 行 ===')

gal = set()
for r in rows:
    if not isinstance(r, dict):
        continue
    # ① listener 有 change
    lis = r.get('listener') or {}
    ch = lis.get('change') if isinstance(lis, dict) else None
    if ch:
        p = r.get('param')
        if p and p != 'empty':
            gal.add(str(p))
    # ② touch_drag/idle + drag_direct 1/2 + 非 circle
    p = str(r.get('param') or '')
    dd = r.get('drag_direct')
    if re.match(r'^touch_(drag|idle)\d+$', p, re.I) and dd in (1, 2) \
            and r.get('kind') != 'circle':
        gal.add(p)

print(f'=== 画廊豁免集（_l2PidsOf 同口径）: {len(gal)} 个 ===')

# ---- 3. 差集 ----
missing = carry_all - gal
print()
print(f'=== 画廊漏掉的 carry 参数: {len(missing)} 个 ===')
# 按用途分类
tv_kw = ('Param20', 'Param39', 'Param50', 'Param51', 'Param53', 'Param54',
         'Param55', 'Param56', 'Param58', 'Param59', 'Param61', 'Param68',
         'Param74', 'Param76', 'Param105', 'Param200', 'Param204', 'Param226')
tv_missing = sorted(missing & set(tv_kw))
print(f'  其中电视相关: {len(tv_missing)} → {tv_missing}')

# 看这 24 个 Param68 出现在哪些 clip
print()
print('=== Param68 出现在哪些 clip 的 carry（电视雪花）===')
for g, v in clips.items():
    c = (v or {}).get('carry') or {}
    if 'Param68' in c:
        print(f'  {g:18s} {c["Param68"]}')

print()
print('=== 结论 ===')
if missing:
    print(f'  画廊豁免集漏 {len(missing)} 个 SIREN 会携带的参数')
    print('  ⇒ 这些参数每帧被 _writeDefaults 写回默认值')
    print('  ⇒ 电视画面永远停在默认值，p（touch_drag27）改了也没用')
    print('  这与实测「p 不驱动任何电视参数」一致：不是 p 没连上行，')
    print('  而是电视参数本身被每帧清空。')