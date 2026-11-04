#!/usr/bin/env python3
"""查导出产物里 enable / ignore 的完整度。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

d = json.load(open(r'D:\azurlane-assetbundle-toolkit\Output\gallery_v2\ship_l2d_map.json',
                   encoding='utf-8'))

n_en = n_ig = n_any = tot = 0
samples = []
for mk, rows in d.items():
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        tot += 1
        has_en = bool(r.get('enable'))
        has_ig = bool(r.get('ignore'))
        if has_en:
            n_en += 1
        if has_ig:
            n_ig += 1
        if has_en or has_ig:
            n_any += 1
            if len(samples) < 6:
                samples.append((mk, r.get('draw'), r.get('enable'), r.get('ignore')))

print('=' * 86)
print('导出产物 enable / ignore 完整度')
print('=' * 86)
print(f'  总条目 {tot}')
print(f'  含 enable  {n_en}')
print(f'  含 ignore  {n_ig}')
print(f'  含任一     {n_any}')
print()
print('样例:')
for mk, draw, en, ig in samples:
    print(f'  {mk}  draw={draw}')
    print(f'    enable={json.dumps(en, ensure_ascii=False)[:120]}')
    print(f'    ignore={json.dumps(ig, ensure_ascii=False)[:120]}')

# 源表对照
src = json.load(open(r'D:\azurlane-assetbundle-toolkit\inputs\azdata\ship_l2d.json',
                     encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]
ata = [r for r in rows if r.get('action_trigger_active')]
e_in = sum(1 for r in ata
           if isinstance(r.get('action_trigger_active'), dict)
           and r['action_trigger_active'].get('enable'))
i_in = sum(1 for r in ata
           if isinstance(r.get('action_trigger_active'), dict)
           and r['action_trigger_active'].get('ignore'))
print()
print('=' * 86)
print('源表对照')
print('=' * 86)
print(f'  action_trigger_active 非空 {len(ata)}/{len(rows)}')
print(f'  其中 enable 非空 {e_in} / ignore 非空 {i_in}')
