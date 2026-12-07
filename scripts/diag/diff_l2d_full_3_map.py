"""第5条 - 3：SIREN 每个配置文件 → 画廊等价物映射，并逐项比对。

## 关键问题（审核可能指出，先自己查）
「画廊只有 3 个文件、SIREN 有 9 个」很可能是**假差异** ——
画廊把等价数据放在 `Output/gallery_v2/*.json` 里，只是文件名不同。
本脚本建立映射并量化比对。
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
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')
KEY = 'feiteliekaer_4'


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


def size_of(p):
    return os.path.getsize(p) if os.path.isfile(p) else None


# ---- 1. defaults.json (478 参数默认值) vs 画廊 moc3_param_ranges.json ----
print('=== 1. defaults.json（SIREN 478 参数默认值）===')
sir_def = load(os.path.join(SIR, f'{KEY}.defaults.json')) or {}
gal_rng = (load(os.path.join(GV, 'moc3_param_ranges.json')) or {}).get(KEY) or {}
print(f'  SIREN defaults: {len(sir_def)} 个参数')
print(f'  画廊 moc3_param_ranges: {len(gal_rng)} 个参数')
common = set(sir_def) & set(gal_rng)
print(f'  交集: {len(common)}')
# SIREN defaults 的结构？
k0 = next(iter(sir_def), None)
print(f'  SIREN 样例 {k0}: {json.dumps(sir_def.get(k0), ensure_ascii=False)[:160]}')
match = mismatch = 0
bad = []
for k in sorted(common):
    sv = sir_def[k]
    gv = gal_rng[k]
    # SIREN value 可能是 [v] 或 {default:...} 或标量
    if isinstance(sv, list):
        sv = sv[0] if sv else None
    elif isinstance(sv, dict):
        sv = sv.get('default', sv.get('value'))
    gd = gv.get('default') if isinstance(gv, dict) else None
    try:
        if sv is not None and gd is not None and abs(float(sv) - float(gd)) < 1e-4:
            match += 1
        else:
            mismatch += 1
            if len(bad) < 8:
                bad.append((k, sv, gd))
    except Exception:
        mismatch += 1
print(f'  默认值一致: {match}  不一致: {mismatch}')
for b in bad:
    print(f'    {b[0]:24s} SIREN={b[1]!r}  画廊={b[2]!r}')

# ---- 2. fades.json vs anim_state.json fades ----
print()
print('=== 2. fades.json（SIREN 转场时长）===')
sir_f = load(os.path.join(SIR, f'{KEY}.fades.json')) or {}
print(f'  SIREN: default={sir_f.get("default")}  transitions={len(sir_f.get("transitions") or {})}')
anim = load(os.path.join(GV, 'anim_state.json')) or {}
g_fades = ((anim.get(KEY) or {}).get('fades')) or {}
print(f'  画廊 anim_state[{KEY}].fades: {len(g_fades)} 条')
if g_fades:
    s_t = sir_f.get('transitions') or {}
    inter = set(s_t) & set(g_fades)
    print(f'  交集: {len(inter)}')
    diff = [(k, s_t[k], g_fades[k]) for k in sorted(inter)
            if abs(float(s_t[k] or 0) - float(g_fades[k] or 0)) > 1e-4][:6]
    print(f'  数值不一致: {len(diff)}')
    for d in diff:
        print(f'    {d[0]:24s} SIREN={d[1]}  画廊={d[2]}')
else:
    print('  ⚠️ 画廊无 fades → 转场时长真缺失')

# ---- 3. l2d.json vs ship_l2d_map / ship_l2d ----
print()
print('=== 3. l2d.json（SIREN 107 entries）===')
sir_l = load(os.path.join(SIR, f'{KEY}.l2d.json')) or {}
print(f'  SIREN entries: {len(sir_l.get("entries") or [])}  idle_index: {len(sir_l.get("idle_index") or [])}')
print(f'  live2d_offset: {sir_l.get("live2d_offset")}')
sl = load(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')) or {}
# 取该模型的行
rows = {k: v for k, v in sl.items() if isinstance(v, dict)}
print(f'  画廊 ship_l2d.json 总行: {len(rows)}')
# 对比 entries 条数
sm = load(os.path.join(GV, 'ship_l2d_map.json')) or {}
_smk = sm.get(KEY) if isinstance(sm, dict) else None
if isinstance(_smk, list):
    per = _smk
elif isinstance(_smk, dict):
    per = _smk.get('rows') or _smk.get('entries') or []
else:
    per = []
print(f'  画廊 ship_l2d_map[{KEY}]: {len(per)} 条（类型 {type(_smk).__name__}）')

# ---- 4. interaction.json vs motion_chain / motion_curve_sets ----
print()
print('=== 4. interaction.json（SIREN 110 clip + animator）===')
sir_i = load(os.path.join(SIR, f'{KEY}.interaction.json')) or {}
clips = sir_i.get('clips') or {}
anim2 = sir_i.get('animator') or {}
print(f'  SIREN clips: {len(clips)}  animator.states: {len(anim2.get("states") or [])}')
mc = load(os.path.join(GV, 'motion_chain.json')) or {}
mcs = load(os.path.join(GV, 'motion_curve_sets.json')) or {}
mc_key = mc.get(KEY) or {}
mcs_key = mcs.get(KEY) or {}
print(f'  画廊 motion_chain[{KEY}]: {len(mc_key) if isinstance(mc_key, dict) else len(mc_key or [])} 键')
print(f'  画廊 motion_curve_sets[{KEY}]: {len(mcs_key) if isinstance(mcs_key, dict) else len(mcs_key or [])} 组')

# ---- 5. char.json vs ??? ----
print()
print('=== 5. char.json（物理/拖拽参数）===')
sir_c = load(os.path.join(SIR, f'{KEY}.char.json')) or {}
print(f'  SIREN: {json.dumps(sir_c, ensure_ascii=False)[:220]}')
pp = load(os.path.join(GV, 'physics_params.json')) or {}
print(f'  画廊 physics_params 有该模型? {KEY in pp}')
