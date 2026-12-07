"""第5条 - 5：精确比对 fades（修正上一版误读）。"""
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


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


sf = (load(os.path.join(SIR, f'{KEY}.fades.json')) or {}).get('transitions') or {}
anim = load(os.path.join(GV, 'anim_state.json')) or {}
gk = anim.get(KEY) or {}
gf = ((gk.get('fades') or {}).get('transitions')) or {}

print(f'SIREN transitions: {len(sf)}   画廊 transitions: {len(gf)}')
print(f'默认值: SIREN={sf and (load(os.path.join(SIR, f"{KEY}.fades.json")) or {}).get("default")}'
      f'  画廊={(gk.get("fades") or {}).get("default")}')
print()

common = set(sf) & set(gf)
only_s = sorted(set(sf) - set(gf))
only_g = sorted(set(gf) - set(sf))
print(f'交集 {len(common)}   只在 SIREN {len(only_s)}   只在画廊 {len(only_g)}')
print()

same = diff = 0
diffs = []
for k in sorted(common):
    try:
        if abs(float(sf[k]) - float(gf[k])) < 1e-6:
            same += 1
        else:
            diff += 1
            if len(diffs) < 10:
                diffs.append((k, sf[k], gf[k]))
    except Exception:
        diff += 1
print(f'共同键：数值一致 {same}  不一致 {diff}')
for d in diffs:
    print(f'  {d[0]:22s} SIREN={d[1]}  画廊={d[2]}')
print()
if only_s:
    print(f'只在 SIREN 的 {len(only_s)} 条（前 20）:')
    print(' ', only_s[:20])
print()
if only_g:
    print(f'只在画廊的 {len(only_g)} 条: {only_g[:20]}')

# 关键：缺失的那些在画廊里是不是走了 default？
sir_f = load(os.path.join(SIR, f'{KEY}.fades.json')) or {}
sir_def = sir_f.get('default')
from collections import Counter
c = Counter(sf[k] for k in only_s)
print()
print(f'只在 SIREN 的 {len(only_s)} 条，取值分布: {c.most_common()}')
print(f'SIREN default = {sir_def}')
gap_same_as_default = sum(1 for k in only_s if abs(float(sf[k]) - float(sir_def)) < 1e-6)
print(f'  其中 == default 的: {gap_same_as_default} / {len(only_s)}')
print()
print('⇒ 结论：' + (
    '缺失的条目全部等于 default 值，画廊用 default 兜底 ⇒ 行为等价，非真差异'
    if gap_same_as_default == len(only_s) else
    f'有 {len(only_s) - gap_same_as_default} 条缺失且不等于 default ⇒ 真差异'))
