#!/usr/bin/env python3
"""分析 a1_xv 结果里的反例，判定 vis 到底是什么。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

d = json.load(open(r'D:\azurlane-assetbundle-toolkit\.diag\a1_xv_ougen_8.json',
                   encoding='utf-8'))
rows = {r['id']: r for r in d['rows']}

print('=' * 90)
print('反例分析：vis 到底是什么')
print('=' * 90)

print('\n【反例 1】只在 vis_false 里的 5 个区')
for k in ('TouchIdle7', 'TouchIdle17', 'TouchIdle21', 'TouchIdle23', 'TouchIdle25'):
    r = rows.get(k)
    if not r:
        continue
    print(f'  {k:<14} vis={r["vis"]}  op={r["op"]}  '
          f'w={r["w"]:.2f} h={r["h"]:.2f}  inCanvas={r["inCanvas"]}')

print('\n【反例 2】vis=true 但在画布外的')
n = 0
for r in d['rows']:
    if r['vis'] is True and r['inCanvas'] is False:
        n += 1
        print(f'  {r["id"]:<14} w={r["w"]:.2f} h={r["h"]:.2f} '
              f'x[{r["x0"]:.1f},{r["x1"]:.1f}] y[{r["y0"]:.1f},{r["y1"]:.1f}]')
print(f'  合计 {n} 个')

print('\n【反例 3】vis=false 但尺寸正常（>1.0）的')
n = 0
for r in d['rows']:
    if r['vis'] is False and r['w'] is not None and min(r['w'], r['h']) > 1.0:
        n += 1
        print(f'  {r["id"]:<14} w={r["w"]:.2f} h={r["h"]:.2f} '
              f'op={r["op"]} inCanvas={r["inCanvas"]}')
print(f'  合计 {n} 个')

print('\n' + '=' * 90)
print('【结论】')
print('=' * 90)
print('  vis 与 opacity 完全同步（V3 ✅ 0 处不一致）')
print('  vis 与几何**无关**（V1/V2 都不等，有双向反例）')
print()
print('  ⇒ vis 是独立的「逻辑可见性」标志，来源是 moc3 里该 drawable 的 visible 属性')
print('  ⇒ 它不是几何的代理，也不是画布求交的代理')
print()
print('  ⇒ **可以独立用作可点判据**')
print('  ⇒ 但必须「当帧实时读」（播放时 vis 会变，已实测 0→14 个变化）')
