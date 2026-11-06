#!/usr/bin/env python3
"""查 gaoxiong_7 那几个「写死」曲线的实际内容，判断是否真的冲突。

## 为什么要查
`gaoxiong_7` 有 146 个被写死参数，其中 4 条进了候选（`Touch_drag19/20/21`）。
但「写死」不等于「冲突」——**如果写死值 == 玩家默认值，就不冲突**。

## 判据
1. 该曲线写死的值
2. 该参数的默认值（moc3 里）
3. 玩家可调范围（`range`）
4. 若写死值在范围**内部**（不是 min/max）⇒ 玩家改了就被覆盖 ⇒ **真冲突**
   若写死值 == min 或 == max ⇒ 可能是「该动作就该归零/满」⇒ **不算冲突**
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
PARAMS = sys.argv[2:] if len(sys.argv) > 2 else ['Touch_drag19', 'Touch_drag20', 'Touch_drag21']

mdir = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion')
print('=' * 90)
print(f'{MODEL} / {PARAMS}')
print('=' * 90)
print(f'motion 目录: {mdir}  存在: {os.path.isdir(mdir)}')

# 源表：参数范围
src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
id2paint = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2paint[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

ranges = {}
for r in rows:
    if id2paint.get(r.get('ship_skin_id')) != MODEL.lower():
        continue
    p = r.get('parameter')
    if p and p != 'empty':
        ranges[str(p)] = r.get('range')

for pn in PARAMS:
    print(f'\n--- {pn} ---')
    print(f'  源表 range: {ranges.get(pn)}')

# 扫所有 motion 里这些参数的曲线
files = sorted(glob.glob(os.path.join(mdir, '*.motion3.json')))
print(f'\n扫描 {len(files)} 个 motion')

hits = {}
for f in files:
    try:
        d = json.load(open(f, encoding='utf-8'))
    except Exception:
        continue
    mname = os.path.basename(f).replace('.motion3.json', '')
    for c in d.get('Curves') or []:
        pid = c.get('Id')
        if pid not in PARAMS:
            continue
        seg = c.get('Segments') or []
        vals = []
        if len(seg) >= 2:
            vals.append(seg[1])
        i = 2
        while i < len(seg):
            t = seg[i]
            if t in (0, 2, 3):
                if i + 2 < len(seg):
                    vals.extend([seg[i + 1], seg[i + 2]])
                i += 3
            elif t == 1:
                if i + 6 < len(seg):
                    vals.extend(seg[i + 1:i + 7])
                i += 7
            else:
                break
        if not vals:
            continue
        lo, hi = min(vals), max(vals)
        hits.setdefault(pid, []).append({
            'motion': mname, 'lo': lo, 'hi': hi,
            'const': (hi - lo) < 1e-6, 'first': vals[0], 'last': vals[-1],
            'segN': len(seg),
        })

for pn in PARAMS:
    hs = hits.get(pn) or []
    const_hs = [h for h in hs if h['const']]
    vary_hs = [h for h in hs if not h['const']]
    print(f'\n--- {pn} 汇总 ---')
    print(f'  出现 {len(hs)} 个 motion：恒定 {len(const_hs)}，有变化 {len(vary_hs)}')
    if const_hs:
        vals = sorted({round(h['first'], 3) for h in const_hs})
        print(f'  恒定值集合: {vals}')
        rg = ranges.get(pn)
        if isinstance(rg, list) and len(rg) >= 2:
            lo_r, hi_r = float(rg[0]), float(rg[1])
            print(f'  参数 range: [{lo_r}, {hi_r}]')
            for v in vals:
                pos = 'min' if abs(v - lo_r) < 1e-6 else ('max' if abs(v - hi_r) < 1e-6 else '**中间**')
                print(f'    写死值 {v} 相对 range 是 {pos}'
                      + ('  ⇒ 玩家改到这里会被覆盖（真冲突）' if pos == '**中间**' else '  ⇒ 是边界值，可能属正常归位'))
    if vary_hs:
        print(f'  有变化的示例: {[(h["motion"], round(h["lo"],2), round(h["hi"],2)) for h in vary_hs[:4]]}')
