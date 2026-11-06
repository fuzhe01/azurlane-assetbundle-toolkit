#!/usr/bin/env python3
"""核对全量 --all 探测的质量，并生成合并方案。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PROBE = os.path.join(ROOT, '.diag', 'param_drawables_probe.json')
PROD = os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json')
CP = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json')

d = json.load(open(PROBE, encoding='utf-8'))
prod = json.load(open(PROD, encoding='utf-8'))
cp = json.load(open(CP, encoding='utf-8'))

print('=' * 84)
print('全量 --all 探测质量')
print('=' * 84)
print(f'  模型数 {len(d)}   总映射 {sum(len(v) for v in d.values())}')

tot_c = tot_h = 0
for k in d:
    ids = [x['id'] for x in (cp.get(k) or [])]
    tot_c += len(ids)
    tot_h += sum(1 for x in ids if x in d[k])
print(f'  装扮命中 {tot_h}/{tot_c} = {tot_h / tot_c * 100:.1f}%'
      if tot_c else '  无装扮参数')

print()
print('=' * 84)
print('与当前产物对比')
print('=' * 84)
print(f'  产物 {len(prod)} 模型   总映射 {sum(len(v) for v in prod.values())}（只有装扮键）')
print(f'  探针 {len(d)} 模型   总映射 {sum(len(v) for v in d.values())}（全参数）')

print()
k = 'ougen_8'
m = d.get(k) or {}
print(f'{k}: 探针 {len(m)} 个参数')
for pn in ('ShoseOff', 'Stock1', 'Stock2', 'Param352', 'Param233',
           'ParamAngleX', 'ParamEyeLOpen', 'Param494'):
    tag = '在' if pn in m else '缺'
    n = len(m.get(pn) or []) if pn in m else 0
    print(f'  {pn:<16} {tag:<4} {n}')

print()
print('=' * 84)
print('合并方案（探针优先，产物补充）')
print('=' * 84)
merged = {}
conf_tot = conf_keep = 0
for k2 in sorted(set(d) | set(prod)):
    a = dict(d.get(k2) or {})
    b = dict(prod.get(k2) or {})
    out = dict(a)
    for pk, pv in b.items():
        if pk in out:
            conf_tot += 1
            # 两边都有：取**并集**（任一方测出的驱动件都算）
            out[pk] = sorted(set(out[pk]) | set(pv))
            conf_keep += 1
        else:
            out[pk] = pv
    if out:
        merged[k2] = out

print(f'  合并后 {len(merged)} 模型   总映射 {sum(len(v) for v in merged.values())}')
print(f'  重叠键 {conf_tot} 个（已取并集）')
print(f'  产物独有键（探针漏测的装扮参数）向合并结果补充了 '
      f'{sum(len(v) for v in merged.values())}')
