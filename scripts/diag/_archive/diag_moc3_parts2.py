#!/usr/bin/env python3
"""精确读出 `parentPartIndices[179/610/613/621]` 的值，并判断右脚鞋到底归哪个 part。

## 目的（把「一只鞋」判死）
```
Core 运行时：ArtMesh235(idx=179) → 'Part36'（有归属、可见）
              ArtMesh845(613)/834(621)/838(610) → ''（空）
⇒ 两种解释：
   A) 它们在 moc3 里的 parentPartIndex = 0xFF 之类哨兵值，或指向一个 opacity=0 的 part
   B) 本项目重建时这一列被写坏
⇒ 读**原始字节**判死
```
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MOC = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')

N_DRAW = 842
N_PART = 310
IDX = {'ArtMesh235': 179, 'ArtMesh838': 610, 'ArtMesh845': 613, 'ArtMesh834': 621}


def scan(b):
    """找「842 个 uint32 且值都 < 310」的块；返回所有候选 offset（步进 4）。"""
    out = []
    for off in range(0, len(b) - N_DRAW * 4, 4):
        vals = struct.unpack_from('<%dI' % N_DRAW, b, off)
        if max(vals) >= N_PART:
            continue
        uniq = len(set(vals))
        if uniq > 10:
            out.append((off, vals, uniq))
    return out


def main():
    print('=' * 92)
    print('精确读 parentPartIndices（ougen_8.moc3）')
    print('=' * 92)

    if not os.path.isfile(MOC):
        print(f'✗ 不存在: {MOC}')
        return 1
    b = open(MOC, 'rb').read()
    print(f'  文件 {len(b)} 字节')

    cands = scan(b)
    print(f'  候选块 {len(cands)} 个')
    if not cands:
        print('  ✗ 没找到候选块 ⇒ moc3 里可能没有这一列（或步长不是 4）')
        return 1

    # 用「ArtMesh235 应该指向 Part36」这个已知锚点筛出正确块。
    # 但 Part36 的**索引**未知（_partIds 非顺序），所以换个锚：
    # 正确块应当在 179 处有值、且在 610/613/621 处是某个**具体整数**（不是空）
    print('\n【逐候选块看 4 个关键下标的值】')
    for off, vals, uniq in cands[:8]:
        key = {nm: vals[i] for nm, i in IDX.items()}
        print(f'  offset=0x{off:x} uniq={uniq}  {key}')

    # 取第一个候选，深入看它是否自洽：
    # parentPartIndices 的语义是「同一 part 的多个 drawable 取相同值」⇒
    # 检查同值分组是否与 310 个 part 的量级吻合
    print('\n【第一个候选块的自洽性检查】')
    off, vals, uniq = cands[0]
    groups = {}
    for i, v in enumerate(vals):
        groups.setdefault(v, []).append(i)
    print(f'  分组数 {len(groups)}（应 ≈ part 数 310）')
    print(f'  最大组大小 {max(len(g) for g in groups.values())}')
    # 提取关注下标的组
    for nm, i in IDX.items():
        v = vals[i]
        same = groups[v]
        print(f'  {nm:<12} idx={i:<4} parentPartIndex={v:<5} 同组 drawable 数={len(same)}'
              f'  同组前几个={same[:6]}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 179 与 610/613/621 落在**不同组** ⇒ 它们归不同 part
    · 若 610/613/621 落在**同一组**且该组只有它们几个 ⇒ 那是一个专属 part
      ⇒ 该 part 的 opacity 决定它们的可见性 ⇒ 找控制该 part 的参数（或该 part 恒 0）
    · 若 610/613/621 的值指向的组**包含 ArtMesh235** ⇒ 同 part，可见性由别的因素决定''')

    return 0


if __name__ == '__main__':
    sys.exit(main())
