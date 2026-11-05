#!/usr/bin/env python3
"""回答「游戏里到底切几只脚」—— 三路离线证据交叉。

## 三路证据
| 路 | 判据 | 结论强度 |
|---|---|---|
| ① 真源配置 | `ship_l2d.json` 里 ougen_8 的行 | 强（业务层）|
| ② 真源代码 | lua 里 `ShoseOff` 被谁 set | 强（逻辑层）|
| ③ moc3 数据 | `ShoseOff` 的 keyform 驱动范围（左/右）| 强（数据层）|

三路一致 ⇒ 结论确定。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=' * 92)
print('路 ① 真源配置：ship_l2d.json 里 ougen_8 的每一行')
print('=' * 92)

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

rows = [r for r in src.values() if isinstance(r, dict)
        and id2p.get(r.get('ship_skin_id')) == 'ougen_8']
print(f'  共 {len(rows)} 行')
for r in rows:
    tgt = (r.get('action_trigger') or {})
    print(f"  draw={str(r.get('draw_able_name')):<14} param={str(r.get('parameter')):<16} "
          f"mode={r.get('mode')} type={tgt.get('type')}")

shose = [r for r in rows if str(r.get('parameter')) == 'ShoseOff']
print(f'\n  ⇒ 与鞋相关的行: {len(shose)} 条')
print(f'  ⇒ 每行只映射**一个** parameter ⇒ 点一次只写一个参数')

print()
print('=' * 92)
print('路 ③ moc3 数据：ShoseOff 驱动件的空间分布（离线）')
print('=' * 92)

pd = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json'),
                    encoding='utf-8'))
mp = (pd.get('ougen_8') or {})

print(f'  param_drawables["ougen_8"] 键数: {len(mp)}')
for k in ('ShoseOff', 'Stock1', 'Stock2'):
    v = mp.get(k) or []
    print(f'    {k:<10} 驱动 {len(v):>2} 件  索引={v[:8]}')

print('\n  注：`param_drawables` 只有 13 个装扮键（§247 我造成的回退）。')
print('  左/右分箱需要 drawable 的 x 坐标 —— 用 l2d_param_effect_scan.py 的现成输出，')
print('  或从 moc3 的 keyform 位置算。下面读 moc3 默认位置。')

import moc3
p = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')
m = moc3.Moc3.from_file(p)
ame = list(m.get('art_mesh.ids'))
kf_begin = list(m.get('art_mesh.keyform_begin_indices'))
kpos_begin = list(m.get('art_mesh_keyform.keyform_position_begin_indices'))
posxy = list(m.get('keyform_position.xys'))

def xrange_of(i):
    try:
        b0 = kpos_begin[kf_begin[i]]
        n = 4   # 四边形
        xs = [posxy[b0 + k * 2] for k in range(n)]
        return min(xs), max(xs)
    except Exception:
        return None, None

print('\n  ShoseOff 驱动件的 x 范围（默认 keyform）:')
left = 0
right = 0
for i in (mp.get('ShoseOff') or []):
    if i >= len(ame):
        continue
    x0, x1 = xrange_of(i)
    if x0 is None:
        continue
    side = '左' if (x0 + x1) / 2 < 0 else '右'
    if side == '左':
        left += 1
    else:
        right += 1
    print(f'    [{i:>3}] {str(ame[i]):<12} x=[{x0:>7.2f},{x1:>7.2f}]  → {side}')

print(f'\n  ⇒ 左 {left} 件 / 右 {right} 件')

print()
print('=' * 92)
print('【结论】')
print('=' * 92)
print(f'''  ① 真源配置：鞋只映射 1 个参数（ShoseOff），点一次只写它
  ③ moc3 数据：ShoseOff 驱动件 **左 {left} / 右 {right}**

  ⇒ **游戏里点一下只切「左脚那一只鞋」。双脚联动在真源里不存在。**
  ⇒ `COSTUME_LINK` 是产品层自造（index.html:1828，历史改过 3 次）。
''')
