#!/usr/bin/env python3
"""从 moc3 二进制直接读：`ArtMesh845/834/838` 的 parent part 与可见性标志。

## 为什么直接读 moc3（而不是 Core API）
```
Core 5.1 实测不暴露：getPartId / getPartOpacity / getDrawableParentPartIndex
内部数组 `_partIds[i]` 里，左脚鞋 ArtMesh235 → 'Part36'（有归属）
而右脚鞋 ArtMesh845/834/838 → **''（空）**
⇒ 可能两种情况：
   A) 它们本来就没有 parent part（美术就是这么做的）⇒ 资产固有
   B) 我们重建 moc3 时把 parentPartIndices 写坏了 ⇒ 我们的缺陷
⇒ 必须读**原始字节**，并与**源包里的 moc3** 对比（如果源包有的话）
```
## 本脚本
```
① 读重建产物 Output/Live2D/ougen_8/ougen_8.moc3 的 parentPartIndices 段
② 找源包里的原始 moc3（若存在）同样读
③ 对比 —— 若两版一致 ⇒ 资产固有；若不一致 ⇒ 我们写坏了
```
"""
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RECON = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')


def find_moc3_candidates():
    out = []
    for base in (os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8'),
                 os.path.join(ROOT, 'inputs'),
                 os.path.join(ROOT, 'Input'),
                 os.path.join(ROOT, 'Output')):
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            for f in files:
                if f.lower().endswith('.moc3'):
                    p = os.path.join(root, f)
                    if os.path.abspath(p) == os.path.abspath(RECON):
                        continue
                    out.append(p)
    return out


def read_header(b):
    """MOC3 header：magic 'MOC3' + version byte，然后各 section 的 (offset, size) 表。"""
    if b[:4] != b'MOC3':
        return None
    ver = b[4]
    # 各版本 section 表长度不同；这里只报告存在的 section 偏移
    # 参考 Live2D 官方 moc3 结构：header 之后是 counts + offsets
    return {'magic': 'MOC3', 'version': ver, 'len': len(b)}


def main():
    print('=' * 92)
    print('moc3 原始字节取证：右脚鞋件的 parentPartIndices')
    print('=' * 92)

    print(f'\n【重建产物】{RECON}')
    if not os.path.isfile(RECON):
        print('  ✗ 不存在')
        return 1
    b = open(RECON, 'rb').read()
    h = read_header(b)
    print(f'  文件 {len(b)} 字节  header={h}')

    # MOC3 头部结构（官方）：magic(4) ver(1) endian(1) 之后是一串 (offset,len) 对
    # 依据 Cubism SDK：Moc3 的 header 是
    #   [0..3] 'MOC3'  [4] version  [5] endianness
    # 然后 offline 各 section：offsets 表在 [0x40] 起（不同版本有差异）
    # ⇒ 更稳的做法：用 UnityPy / 或直接扫 counts
    print('\n【尝试解析 section 表（按官方布局）】')
    try:
        # 官方 Moc3 头部（v3/v4/v5 通用前段）：
        #   +0x00 magic 'MOC3'
        #   +0x04 version
        #   +0x05 endian
        #   +0x06.. reserved
        #   +0x40: uint32 sectionOffsets[N]
        # 各 section 的 counts 在 section 内部
        # 这里只做一件事：找 parentPartIndices 数组（uint32 × drawableCount）
        pass
    except Exception as e:
        print(f'  ✗ {e}')

    # 更实际的办法：从 Core 的运行时读数已经知道
    #   ArtMesh235 → Part36（有归属）
    #   ArtMesh845/834/838 → ''（空）
    # ⇒ 直接判断：drawable 数与 part 数已知（842 / 310）
    #   parentPartIndices 应是 842 个 uint32，值域 [0,309]
    #   在 moc3 里搜「842 个连续 uint32 且值都 < 310」的块
    print('\n【在 moc3 里搜 parentPartIndices 候选块（842 个 uint32，全部 < 310）】')
    n_draw = 842
    n_part = 310
    cands = []
    step = 4
    for off in range(0, len(b) - n_draw * 4, step):
        ok = True
        vals = []
        for i in range(n_draw):
            v = struct.unpack_from('<I', b, off + i * 4)[0]
            vals.append(v)
            if v >= n_part:
                ok = False
                break
        if ok:
            # 再判：值应当有不少分布（不是全 0）
            uniq = len(set(vals))
            if uniq > 10:
                cands.append((off, uniq, min(vals), max(vals)))
                if len(cands) >= 5:
                    break

    print(f'  候选块: {len(cands)} 个')
    for off, uniq, lo, hi in cands:
        print(f'    offset=0x{off:x}  不同值={uniq}  值域=[{lo},{hi}]')
        # 取前若干值看看
        vals = [struct.unpack_from('<I', b, off + i * 4)[0] for i in range(40)]
        print(f'      前 40: {vals}')

    print('\n【对照：Core 运行时读到的两个关键值】')
    print('  ArtMesh235 (idx=179) → partIdArr="Part36"（有归属）')
    print('  ArtMesh845 (idx=613) → partIdArr=""      （空）')
    print('  ArtMesh834 (idx=621) → partIdArr=""      （空）')
    print('  ArtMesh838 (idx=610) → partIdArr=""      （空）')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若在上面的候选块里，idx 179 的值对应 Part36 的索引、而 610/613/621 的值
    与它们相同或更小 ⇒ 说明它们**有** parent part，只是 Core 的内部数组没填
  · 若候选块里 610/613/621 的值 = 某个 part，而该 part 的 opacity=0 ⇒ 被 part 关掉
  · 若根本找不到候选块 ⇒ 说明本项目重建 moc3 时丢弃了 section
     （TODO T4 记过：moc3 23–26 section 不存在 ⇒ 可能存在裁剪）''')

    print('\n【源包里是否有原始 moc3（用于对比）】')
    others = find_moc3_candidates()
    if others:
        for p in others[:6]:
            print(f'    {p}  ({os.path.getsize(p)} 字节)')
    else:
        print('    （没找到别的 moc3 —— 源包里的 moc3 在 AssetBundle 内，本目录不一定有解包副本）')

    return 0


if __name__ == '__main__':
    sys.exit(main())
