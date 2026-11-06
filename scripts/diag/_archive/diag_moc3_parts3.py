#!/usr/bin/env python3
"""用「已知锚点」定位真正的 parentPartIndices 段。

## 锤子（已知事实）
```
Core 运行时：ArtMesh235(idx=179) 的 partIdArr = 'Part36'
⇒ 「Part36」这个字符串在 moc3 的字符串池里，而 parentPartIndices[179] 应当
  **等于** `getPartIndex('Part36')`。但 Core 不暴露 getPartIndex→名字的映射…
⇒ 换个锚：**同 part 的 drawable 应当共享 parentPartIndex**，
  而 ArtMesh235 与 ArtMesh677（同为左脚鞋的可见/隐藏对）来自同一美术件
⇒ 用「同一批邻接 drawable 共享同一个值」这个结构性约束筛段
```
## 更可靠的锚（直接用结构约束）
```
parentPartIndices 必须是 **842 个 uint32**，且：
  ① 全部 < 310（part 数）
  ② **分组数应接近 310**（每个 part 至少被一个 drawable 引用）
  ③ 值应当是**非递减**或者**按语义聚簇**（同 part 的 drawable 通常相邻）
⇒ 上一轮扫到的块「分组数 120、最大组 536」明显不符合 ② ⇒ 不是真段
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


def main():
    print('=' * 92)
    print('用结构约束定位真正的 parentPartIndices 段')
    print('=' * 92)

    b = open(MOC, 'rb').read()
    print(f'  文件 {len(b)} 字节  {N_DRAW} drawable  {N_PART} part')
    print(f'  期望：段长 {N_DRAW*4} 字节')

    hits = []
    for off in range(0, len(b) - N_DRAW * 4, 4):
        vals = struct.unpack_from('<%dI' % N_DRAW, b, off)
        if max(vals) >= N_PART:
            continue
        uniq = len(set(vals))
        # ② 分组数应接近 part 数（每个 part 至少一个 drawable）
        if uniq < 120:
            continue
        # ③ 最大组不能过大（一个 part 挂 536 个 drawable 不合常理）
        groups = {}
        for v in vals:
            groups[v] = groups.get(v, 0) + 1
        mx = max(groups.values())
        if mx > 60:
            continue
        hits.append((off, uniq, mx, min(vals), max(vals)))

    print(f'\n  符合结构约束的段: {len(hits)} 个')
    for off, uniq, mx, lo, hi in hits[:10]:
        vals = struct.unpack_from('<%dI' % N_DRAW, b, off)
        print(f'\n  ★ offset=0x{off:x}  分组数={uniq}  最大组={mx}  值域=[{lo},{hi}]')
        for nm, i in (('ArtMesh235', 179), ('ArtMesh838', 610),
                      ('ArtMesh845', 613), ('ArtMesh834', 621),
                      ('ArtMesh677', 459), ('ArtMesh258', 187)):
            v = vals[i]
            same = [k for k in range(N_DRAW) if vals[k] == v][:8]
            print(f'      {nm:<12} idx={i:<4} → part {v:<4} 同组 {len([k for k in range(N_DRAW) if vals[k]==v])} 个'
                  f' 前几个={same}')

    if not hits:
        print('  ✗ 没有段符合结构约束')
        print('  ⇒ moc3 里可能根本没有 parentPartIndices（或它被压缩/用别的编码）')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 ArtMesh235 与 ArtMesh838/845/834 的 part 值**不同** ⇒ 不同部件
  · 若 838/845/834 的 part 值与 **ArtMesh235 相同** ⇒ 同部件，
    那它们 op=0 只能由 drawable 自身的可见性标志决定（=美术固定隐藏）
  · 若三段也找不到 ⇒ 本项目重建的 moc3 可能缺这一列（需与源包 moc3 对比）''')

    return 0


if __name__ == '__main__':
    sys.exit(main())
