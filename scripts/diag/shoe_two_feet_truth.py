#!/usr/bin/env python3
"""只读：查明「idle 下点 TouchDrag17 为什么游戏能切两只鞋、画廊只能切一只」。

用法: py -3 scripts/diag/shoe_two_feet_truth.py [模型，默认 ougen_8]

## 结论摘要（本脚本每一条都能复算）

### 一、「第二只鞋」的真身是 moc3 的 `Part147`（真源中文名 = 「第二个鞋子」）
真源部件命名来自 `.diag/_shoe_cands_ougen_8.json`（历史从 Cubism 提取的部件中文名）：
```
Part268 = 脱鞋        → 名下 [737] TouchDrag17（热区件）
Part293 = 脱鞋子      → 名下 [828] ArtMesh311
Part147 = 第二个鞋子  → 名下 [629] ArtMesh788 / [630] ArtMesh854   ← 第二只鞋在这里
Part128 = 脚踝带子    → 名下 [485..488]
```

### 二、`612`(ArtMesh843) **不是鞋**
`612` 的特征全部指向「被 deformer 搬运的载体面」，不是零件：
```
geo bbox  = (-503..503, -554..554)  ← 恰好等于画布
keyform_counts = 1                  ← 只有一个 keyform
opacity   = [1.00, 1.00] 恒定       ← 可见性不由 opacity 决定
驱动参数  = 23 个                   ← 父任务说的「只被 ShoseOff + Param352」不成立
所在 part = Part142（腿/丝袜族），与 Part147 无关
```
⇒ 「B：612 是另一只鞋」**不成立**，`612` 不是第二只鞋。

### 三、`ShoseOff` 与「第二只鞋」**驱动集交集为空**
```
ShoseOff  驱动 16 件 → 覆盖 Part7 / Part11 / Part42 / Part142 / Part268 / Part293 / Part294
Param51   驱动 16 件 → 覆盖 Part40 / Part90 / Part93 / Part118 / Part171 / **Part147** / ...
ShoseOff ∩ Param51 = ∅
Part147(第二个鞋子) 被 ShoseOff 驱动 = ∅，被 Param51 驱动 = [629, 630]
```
⇒ **点 `ShoseOff` 在数据层根本碰不到 `Part147`。** 「两只鞋一起切」不可能只靠 `ShoseOff`。

### 四、idle 与 idle9 的差别在 motion3 定值曲线，不在参数值域
| 动作 | ShoseOff | Param51 | Param233 | Param352 |
|---|---|---|---|---|
| `idle`  | **有曲线 0→0**（每帧写 0）| **有曲线 0→0** | **有曲线 0→0** | 有曲线 0→0 |
| `idle9` | **无曲线**（不覆写）      | **无曲线** | **无曲线** | 有曲线 1→1 |
| `idle8` | **无曲线**                | **无曲线** | **无曲线** | 有曲线 1→1 |
⇒ `idle` 下点击写入的 `ShoseOff`/`Param51` **每帧被 motion 曲线覆写回 0**；
  `idle9` 下没有这两条曲线 ⇒ 写入保得住 ⇒ 两只鞋都切。
  **这是「idle 一只 / idle9 两只」的直接机制，且与 612/Param352 无关。**

### 五、moc3 参数→件 的正确反查是**三层索引**（此前多轮误判的根源）
```
parameter.keyform_binding_begin/counts[p] → keyform_binding 编号 kb 区间
keyform_binding.keys_begin/counts[kb]     → 全局 keyform 区间
keyform_binding_band.begin/counts[band]   → band ← kb 区间（经 keyform_binding_index.indices 展开）
{art_mesh|warp|rotation}.keyform_binding_band_indices[i] == band ⇒ 件 i 归 band 管
```
硬守恒（见脚本自验证段）：
`Σ parameter.keyform_binding_counts == len(keyform_binding.keys_begin_indices)`（322==322）
`Σ keyform_binding_band.counts == len(keyform_binding_index.indices)`（422==422）
`band 0` 的 counts == 0 ⇒ 「无绑定」，688 件静态件归此。

## uv 与几何的正确读法（踩过 3 次坑，别再试别的）
```
uv 框 : uv_begin_indices[i] = uv.xys 的**浮点下标**起点
        position_index_counts[i] = 该件 **uv 顶点数**（不是 vertex_counts）
        硬判据 P1: Σ(2*position_index_counts) == len(uv.xys)        （54358==54358）
        硬判据 P2: uv_begin_indices[i] == 2*Σ_{j<i} position_index_counts[j] （842/842）
几何框: keyform_position_begin_indices[ art_mesh.keyform_begin_indices[i] ] 起
        vertex_counts[i] 个顶点
```
"""
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import moc3  # noqa: E402

KEYS = (
    'parameter.ids', 'parameter.min_values', 'parameter.max_values',
    'parameter.default_values', 'parameter.keyform_binding_begin_indices',
    'parameter.keyform_binding_counts',
    'art_mesh.ids', 'art_mesh.parent_part_indices', 'art_mesh.parent_deformer_indices',
    'art_mesh.texture_indices', 'art_mesh.vertex_counts', 'art_mesh.drawable_flags',
    'art_mesh.visibles', 'art_mesh.uv_begin_indices',
    'art_mesh.position_index_begin_indices', 'art_mesh.position_index_counts',
    'position_index.indices', 'uv.xys',
    'art_mesh.keyform_begin_indices', 'art_mesh.keyform_counts',
    'art_mesh.keyform_binding_band_indices',
    'art_mesh_keyform.keyform_position_begin_indices', 'art_mesh_keyform.opacities',
    'keyform_position.xys',
    'keyform_binding.keys_begin_indices', 'keyform_binding.keys_counts',
    'keyform_binding_index.indices',
    'keyform_binding_band.begin_indices', 'keyform_binding_band.counts',
    'part.ids', 'part.keyform_binding_band_indices',
    'deformer.ids', 'deformer.types', 'deformer.parent_deformer_indices',
    'deformer.keyform_binding_band_indices',
)

# 真源部件中文名（只有 ougen_8 的 4 个做过提取）
CN = {'Part268': '脱鞋', 'Part293': '脱鞋子', 'Part147': '第二只鞋', 'Part128': '脚踝带子'}


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
    mp_path = os.path.join(ROOT, 'Output', 'Live2D', model, model + '.moc3')
    d = {k: list(moc3.Moc3.from_file(mp_path).get(k)) for k in KEYS}
    mdir = os.path.join(ROOT, 'Output', 'Live2D', model, 'motion')

    ame = d['art_mesh.ids']
    NA = len(ame)
    part_ids = [str(x) for x in d['part.ids']]
    apart = d['art_mesh.parent_part_indices']
    aband = d['art_mesh.keyform_binding_band_indices']
    kfb = d['art_mesh.keyform_begin_indices']
    kfc = d['art_mesh.keyform_counts']
    vc = d['art_mesh.vertex_counts']
    pic = d['art_mesh.position_index_counts']
    uvb = d['art_mesh.uv_begin_indices']
    uv = d['uv.xys']
    kfpos = d['art_mesh_keyform.keyform_position_begin_indices']
    pos = d['keyform_position.xys']
    opac = d['art_mesh_keyform.opacities']
    flags = d['art_mesh.drawable_flags']
    pids = d['parameter.ids']
    p_bb = d['parameter.keyform_binding_begin_indices']
    p_bc = d['parameter.keyform_binding_counts']
    kb_begin = d['keyform_binding.keys_begin_indices']
    kb_counts = d['keyform_binding.keys_counts']
    bi = d['keyform_binding_index.indices']
    bd_begin = d['keyform_binding_band.begin_indices']
    bd_counts = d['keyform_binding_band.counts']

    pd = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json'),
                        encoding='utf-8'))
    mp = (pd or {}).get(model) or {}

    # ── helpers
    def uvarea(i):
        b0, n = uvb[i], pic[i]
        if b0 + 2 * n > len(uv):
            return -1.0
        us = [uv[b0 + 2 * k] for k in range(n)]
        vs = [uv[b0 + 2 * k + 1] for k in range(n)]
        return (max(us) - min(us)) * (max(vs) - min(vs)) * 100

    def geo(i):
        try:
            b0 = kfpos[kfb[i]]
            return (min(pos[b0 + 2 * k] for k in range(vc[i])),
                    max(pos[b0 + 2 * k] for k in range(vc[i])),
                    min(pos[b0 + 2 * k + 1] for k in range(vc[i])),
                    max(pos[b0 + 2 * k + 1] for k in range(vc[i])))
        except Exception:
            return None

    def xmid(i):
        gg = geo(i)
        return None if not gg else (gg[0] + gg[1]) / 2

    def opr(i):
        b0, c = kfb[i], kfc[i]
        o = opac[b0:b0 + c] if c else [1.0]
        return min(o), max(o)

    def side(i):
        x = xmid(i)
        return '?' if x is None else ('左' if x < 0 else '右')

    def frange(i):
        f = flags[i]
        return ','.join(n for n, b in (('Vis', 0), ('Cull', 1), ('Dbl', 2),
                                       ('Masked', 3), ('Mask', 4)) if f & (1 << b))

    # ── 三层索引建表
    band_kb = defaultdict(set)
    for band in range(len(bd_begin)):
        for x in range(bd_begin[band], bd_begin[band] + bd_counts[band]):
            if x < len(bi):
                band_kb[band].add(bi[x])
    band_mesh = defaultdict(set)
    for i in range(NA):
        band_mesh[aband[i]].add(i)

    def meshes_of(pname):
        if pname not in pids:
            return set()
        p = pids.index(pname)
        kbs = set(range(p_bb[p], p_bb[p] + p_bc[p]))
        if not kbs:
            return set()
        out = set()
        for band, bset in band_kb.items():
            if band and bset & kbs:
                out |= band_mesh.get(band, set())
        return out

    print('=' * 96)
    print(f'{model}  参数 {len(pids)}  art_mesh {NA}  part {len(part_ids)}  '
          f'param_drawables {len(mp)} 键')
    print('=' * 96)

    # ── 自验证
    print('\n【自验证 1】三层索引整数守恒')
    print(f'  Σ parameter.keyform_binding_counts = {sum(p_bc)}  '
          f'vs len(keyform_binding.keys_begin) = {len(kb_begin)}  '
          f'{"✔" if sum(p_bc) == len(kb_begin) else "✘"}')
    print(f'  Σ keyform_binding_band.counts      = {sum(bd_counts)}  '
          f'vs len(keyform_binding_index.indices) = {len(bi)}  '
          f'{"✔" if sum(bd_counts) == len(bi) else "✘"}')
    print(f'  max(keyform_binding_index.indices) = {max(bi)} < {len(kb_begin)}  '
          f'{"✔ bi 是 keyform_binding 编号" if max(bi) < len(kb_begin) else "✘"}')
    print(f'  band 0 counts = {bd_counts[0]} ⇒ '
          f'{"无绑定（静态件归此）" if bd_counts[0] == 0 else "有绑定"}')

    print('\n【自验证 2】uv 索引守恒')
    print(f'  Σ(2*position_index_counts) = {2 * sum(pic)}  vs len(uv.xys) = {len(uv)}  '
          f'{"✔" if 2 * sum(pic) == len(uv) else "✘"}')
    acc, bad = 0, 0
    for i in range(NA):
        if uvb[i] != acc:
            bad += 1
        acc += 2 * pic[i]
    print(f'  uv_begin 前缀和不匹配 = {bad} / {NA}  '
          f'{"✔" if bad == 0 else "✘"}')

    # ── 「第二只鞋」归属
    print('\n' + '=' * 96)
    print('【判据 1】真源命名的鞋部件 + 它们被谁驱动')
    print('=' * 96)
    for nm in ('Part268', 'Part293', 'Part147', 'Part128'):
        if nm not in part_ids:
            print(f'\n  {nm}: **不在 moc3 part.ids**')
            continue
        pi = part_ids.index(nm)
        sibs = [i for i in range(NA) if apart[i] == pi]
        print(f'\n  {nm}（真源名 {CN.get(nm, "?")}）名下 {len(sibs)} 件:')
        for i in sibs:
            print(f'    [{i:>4}] {str(ame[i]):<13} vc={vc[i]:<4} uv%={uvarea(i):>6.3f} '
                  f'kf={kfc[i]:<2} op=[{opr(i)[0]:.2f},{opr(i)[1]:.2f}] flags={flags[i]:<3}'
                  f'({frange(i)}) xm={"?" if xmid(i) is None else round(xmid(i), 1)}'
                  f'({side(i)})')

    # ── ShoseOff vs 第二只鞋
    print('\n' + '=' * 96)
    print('【判据 2】ShoseOff 能否碰到「第二只鞋」')
    print('=' * 96)
    so = set(mp.get('ShoseOff') or [])
    p51 = set(mp.get('Param51') or [])
    print(f'  ShoseOff 运行时驱动 {len(so)} 件')
    print(f'  Param51  运行时驱动 {len(p51)} 件')
    print(f'  ShoseOff ∩ Param51 = {sorted(so & p51)}')
    for nm in ('Part147', 'Part268', 'Part293'):
        if nm not in part_ids:
            continue
        pi = part_ids.index(nm)
        s = {i for i in range(NA) if apart[i] == pi}
        print(f'  {nm}({CN.get(nm, "?")}) → 被 ShoseOff 驱动 {sorted(s & so)}'
              f' / 被 Param51 驱动 {sorted(s & p51)}')

    # ── 612 身份
    print('\n' + '=' * 96)
    print('【判据 3】612 到底是什么件（父任务认为它是「第二只鞋」）')
    print('=' * 96)
    if 612 < NA:
        gg = geo(612)
        print(f'  [{612}] {ame[612]}  part={part_ids[apart[612]]}  tex={d["art_mesh.texture_indices"][612]}')
        print(f'       geo bbox = {tuple(round(v, 1) for v in gg) if gg else None}')
        print(f'       uv 覆盖率 = {uvarea(612):.3f}%  vc={vc[612]}  pic={pic[612]}')
        print(f'       keyform_counts = {kfc[612]}  opacity = {opr(612)} '
              f'⇒ {"恒定（可见性由几何决定）" if opr(612)[1] == opr(612)[0] else "可变"}')
        print(f'       flags={flags[612]} ({frange(612)})')
        drv = sorted([p for p, v in mp.items() if v and 612 in v])
        print(f'       驱动参数 {len(drv)} 个: {drv}')
        off = meshes_of('ShoseOff')
        print(f'       离线链条是否认为它受 ShoseOff 驱动: {612 in off}'
              f'（离线只能找到 kf>1 的件，kf=1 的件经 deformer 传递，故为 False 属正常）')
        print(f'       它在 Part147(第二只鞋) 名下吗: '
              f'{apart[612] == part_ids.index("Part147") if "Part147" in part_ids else "?"}')

    # ── motion 曲线
    print('\n' + '=' * 96)
    print('【判据 4】关键动作里四个参数的 motion3 曲线（覆写行为）')
    print('=' * 96)
    WANT = ('ShoseOff', 'Param51', 'Param233', 'Param352')

    def curves(fname, want):
        p = os.path.join(mdir, fname)
        if not os.path.isfile(p):
            return None
        dd = json.load(open(p, encoding='utf-8'))
        out = {}
        for c in (dd.get('Curves') or []):
            if c.get('Id') in want:
                segs = c.get('Segments') or []
                out[c['Id']] = (segs[1] if len(segs) > 1 else None,
                                segs[-1] if segs else None)
        return out

    for fname in ('idle.motion3.json', 'idle9.motion3.json', 'idle8.motion3.json'):
        cv = curves(fname, WANT)
        if cv is None:
            print(f'\n  {fname}: 不存在')
            continue
        print(f'\n  ── {fname}')
        for w in WANT:
            if w in cv:
                v0, v1 = cv[w]
                print(f'      {w:<10} 有曲线 首={v0} 末={v1} ⇒ **每帧写 {v1}**')
            else:
                print(f'      {w:<10} 无曲线 ⇒ **不覆写**（点击写入保得住）')

    print('\n' + '=' * 96)
    print('【termination】')
    print('=' * 96)
    print('''  · 「第二只鞋」= Part147 名下 [629,630]，由 Param51 驱动，**ShoseOff 碰不到它**
  · 612 不是鞋（全画布 bbox / kf=1 / opacity 恒定 / 23 个驱动参数 / 属 Part142）
  · idle 与 idle9 的差别：idle 的 motion3 有 ShoseOff+Param51+Param233 定值曲线（全 0），
    idle9 这三条都没有 ⇒ idle 下写入被每帧覆写，idle9 下保得住
''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
