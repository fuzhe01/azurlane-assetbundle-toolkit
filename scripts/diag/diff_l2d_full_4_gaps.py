"""第5条 - 4：两个真差异的深挖
① fades.json 462 条 vs 画廊 2 条 —— 缺什么、影响什么
② char.json 的 DragRateX/Y / DampingTime / ResponseClick —— 画廊有没有等价实现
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
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
KEY = 'feiteliekaer_4'


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


src = io.open(HTML, encoding='utf-8').read()

print('=== ① fades.json 462 条 vs 画廊 ===')
sf = load(os.path.join(SIR, f'{KEY}.fades.json')) or {}
trans = sf.get('transitions') or {}
print(f'  SIREN default={sf.get("default")}  transitions={len(trans)}')
vals = list(trans.values())
if vals:
    from collections import Counter
    c = Counter(vals)
    print(f'  取值分布（前 6）: {c.most_common(6)}')

anim = load(os.path.join(GV, 'anim_state.json')) or {}
gk = anim.get(KEY) or {}
print(f'  画廊 anim_state[{KEY}] 顶层键: {sorted(gk.keys()) if isinstance(gk, dict) else type(gk).__name__}')
print(f'  画廊 fades: {gk.get("fades")}')
print()

# 画廊有没有别的地方存转场时长
print('  画廊页面里怎么定转场时长（fade）:')
for pat, label in ((r'fadeIn|fade_in', 'fadeIn'),
                   (r'fadeOut|fade_out', 'fadeOut'),
                   (r'TransitionDuration|m_TransitionDuration', 'TransitionDuration'),
                   (r'fades', 'fades')):
    n = len(re.findall(pat, src))
    print(f'    {label:22s} 页面出现 {n} 次')
print()
# 搜数据文件里有没有转场
for fn in ('anim_state.json', 'motion_chain.json'):
    d = load(os.path.join(GV, fn)) or {}
    k = d.get(KEY)
    if isinstance(k, dict):
        print(f'  {fn}[{KEY}] keys: {sorted(k.keys())[:10]}')
print()

print('=== ② char.json 的四个参数 ===')
sc = load(os.path.join(SIR, f'{KEY}.char.json')) or {}
for k, v in sc.items():
    if k == 'physicsFile':
        continue
    print(f'  {k:16s} = {json.dumps(v, ensure_ascii=False)}')
print()
print('  页面里有没有等价实现:')
for pat, label in (
        (r'DragRateX|dragRateX|drag_rate_x', 'DragRateX'),
        (r'DragRateY|dragRateY|drag_rate_y', 'DragRateY'),
        (r'DampingTime|dampingTime|damping', 'DampingTime'),
        (r'ResponseClick|responseClick', 'ResponseClick'),
        (r'reactPos|react_pos', 'reactPos'),
        (r'screenPos|screen_pos', 'screenPos'),
):
    n = len(re.findall(pat, src))
    print(f'    {label:16s} 页面 {n} 次')
print()
# 真源里这些参数的语义
print('=== 真源里 DragRate / DampingTime 的用法（若有）===')
LUADIR = r'D:\AzurLaneLuaScripts\CN'
if os.path.isdir(LUADIR):
    found = 0
    for root, _, files in os.walk(LUADIR):
        for f in files:
            if not f.endswith('.lua'):
                continue
            p = os.path.join(root, f)
            try:
                t = io.open(p, encoding='utf-8', errors='ignore').read()
            except Exception:
                continue
            for kw in ('DragRateX', 'DampingTime', 'ResponseClick'):
                if kw in t:
                    idx = t.find(kw)
                    ln = t[:idx].count('\n') + 1
                    print(f'  {os.path.relpath(p, LUADIR)}:{ln}  {kw}')
                    found += 1
                    break
        if found >= 6:
            break
    if not found:
        print('  ❌ 真源 Lua 里零命中（说明这三个是 Unity prefab 侧参数，不在 Lua）')
