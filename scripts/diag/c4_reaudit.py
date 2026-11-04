#!/usr/bin/env python3
"""C4 重审：用户裁定「不在画面中的判定区**绝对不可点**」⇒ 我之前的「保持全可点」是错的。

## 我错在哪

我 2026-11-04 的结论是「web 端不可复刻 ⇒ 保持全部登记区始终可点」。
用户现在明确裁定：**不在画面中的判定区绝对是不可点的**。

这意味着「框在画布外 ⇒ 不可点」不是我误杀，**它就是正确行为**。
我把「44 → 11」当成了事故，但它可能是**正确结果**。

## 必须重新回答的问题

我之前拒绝了这条判据，核心理由是「§51 说那些框是设计上的停放位」。
但用户这句话推翻了这个前提 —— 停放位**也不该可点**。

## 本脚本要量清的东西

对 ougen_8 的 44 个 Touch*：
1. 静止态在画布内的 11 个，在画布外的 33 个
2. **那 33 个里，哪些是「会随动作进画面」的**（= 播对应动作时才可见、才该可点）
3. 分组：`TouchHead/Body/Special` 三个标准区与 `TouchIdle*/TouchDrag*` 的关系
4. 关键判据：**用户实际能点到的区，是否都在那 11 个里**

用法:
  py -3 scripts/diag/c4_reaudit.py
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(os.path.join(ROOT, '.diag', 'c4_ppu.json'), encoding='utf-8') as f:
    d = json.load(f)

print('=' * 90)
print('C4 重审：用户裁定「不在画面中绝对不可点」')
print('=' * 90)
print(f'画布 x[{d["xmin"]:.2f},{d["xmax"]:.2f}]  y[{d["ymin"]:.2f},{d["ymax"]:.2f}]')
print(f'ppu = {d["imPPU"]}  im = {d["imW"]}×{d["imH"]}')

rows = d['rows']
ins = [r for r in rows if r['intersects']]
outs = [r for r in rows if not r['intersects']]

print(f'\nTouch* 共 {len(rows)}：画布内 {len(ins)} / 画布外 {len(outs)}')

print('\n' + '-' * 90)
print('【画布内（按用户裁定 = 可点）】')
for r in sorted(ins, key=lambda x: x['id']):
    print(f'  {r["id"]:<18} 中心({ (r["x0"]+r["x1"])/2:8.2f},{(r["y0"]+r["y1"])/2:8.2f})  '
          f'尺寸 {r["x1"]-r["x0"]:.2f}×{r["y1"]-r["y0"]:.2f}')

print('\n' + '-' * 90)
print('【画布外（按用户裁定 = 不可点）】')
for r in sorted(outs, key=lambda x: x['id']):
    cx, cy = (r['x0'] + r['x1']) / 2, (r['y0'] + r['y1']) / 2
    # 判断是「离得很远」还是「刚出边界」
    dx = min(abs(cx - d['xmin']), abs(cx - d['xmax']))
    dy = min(abs(cy - d['ymin']), abs(cy - d['ymax']))
    print(f'  {r["id"]:<18} 中心({cx:9.2f},{cy:9.2f})  距边界 dx={dx:.1f} dy={dy:.1f}')

# 分类统计
print('\n' + '-' * 90)
print('【分类】')


def kind(name):
    n = name.lower()
    if n.startswith('touchhead'):
        return 'Head'
    if n.startswith('touchbody'):
        return 'Body'
    if n.startswith('touchspecial'):
        return 'Special'
    if n.startswith('touchidle'):
        return 'Idle'
    if n.startswith('touchdrag'):
        return 'Drag'
    return 'Other'


import collections
c = collections.defaultdict(lambda: [0, 0])
for r in rows:
    k = kind(r['id'])
    c[k][0 if r['intersects'] else 1] += 1

print(f'{"类":<10}{"画布内":>8}{"画布外":>8}')
for k in ('Head', 'Body', 'Special', 'Idle', 'Drag', 'Other'):
    if k in c:
        print(f'{k:<10}{c[k][0]:>8}{c[k][1]:>8}')

print('\n' + '=' * 90)
print('【结论】')
print(f'  按用户裁定，可点区 = 画布内 {len(ins)} 个，不可点 = 画布外 {len(outs)} 个')
print(f'  我之前「保持全可点」让 {len(outs)} 个画布外的区也能响应 —— 这是错的。')
print()
print('  修复方向：在 geomOf 里加「顶点包围盒与画布求交」，画布外直接 return null。')
print(f'  预期：可用区 {len(rows)} → {len(ins)}，Δ = {len(ins)-len(rows)} '
      f'({(len(ins)-len(rows))/len(rows)*100:+.1f}%)')
print()
print('  ⚠️ 但必须先验证一件事：这 33 个「画布外」里，有没有**播动作时会进画面**的？')
print('     若有，则它们播对应动作时应该变成可点 —— 这需要运行时逐动作验证。')
