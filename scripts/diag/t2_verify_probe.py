#!/usr/bin/env python3
"""核对重跑后的探测缓存：ougen_8 的 13 个装扮参数是否全部命中。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, '.diag', 'param_drawables_probe.json')
d = json.load(open(P, encoding='utf-8'))

TARGETS = ['ShoseOff', 'Stock1', 'Stock2', 'Cloth1', 'Cloth2', 'Cloth3',
           'BondEyes', 'BondMouth', 'ChestMoney', 'NeckMoney', 'MoveCamera',
           'ShowStar', 'L2dPlusShowStar']

print('=' * 80)
print('重跑后的探测缓存核对')
print('=' * 80)
print(f'  缓存模型数: {len(d)}')

mp = d.get('ougen_8') or {}
print(f'  ougen_8 键数: {len(mp)}')

print('\n【13 个装扮参数】')
hit = 0
for k in TARGETS:
    ok = k in mp
    if ok:
        hit += 1
    print(f'  {k:<18} {("OK  映射 " + str(len(mp[k]) if isinstance(mp[k], list) else "?")) if ok else "X  缺失"}')
print(f'\n  => 命中 {hit} / {len(TARGETS)}')

print('\n【全库装扮参数命中率（前 12 个模型）】')
cp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json'),
                    encoding='utf-8'))
for mk in sorted(d.keys())[:12]:
    ids = [e['id'] for e in (cp.get(mk) or [])]
    m2 = d.get(mk) or {}
    h = sum(1 for x in ids if x in m2)
    print(f'  {mk:<18} 装扮 {len(ids):>2} 命中 {h:>2}')

# 全库总命中
tot = 0
hitall = 0
for mk in d:
    ids = [e['id'] for e in (cp.get(mk) or [])]
    m2 = d.get(mk) or {}
    tot += len(ids)
    hitall += sum(1 for x in ids if x in m2)
print(f'\n  全库: 装扮参数 {tot} 个，命中 {hitall} 个 ({hitall/tot*100:.1f}%)' if tot else '')
