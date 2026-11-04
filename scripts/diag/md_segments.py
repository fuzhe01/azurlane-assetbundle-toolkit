#!/usr/bin/env python3
"""识别 `global-metadata.dat`（v31）的各个数据段：段起点 + 元素 stride。

为什么必须做这一步（C4 取证的血泪）：
  · Il2CppDumper 里 v24 的 `Il2CppTypeDefinition` 是 **92 字节**，我按 92 算，
    v31 实测是 **88 字节** ⇒ size % 92 != 0，脚本直接报「找不到数组」。
  · `CubismHitDrawable` 的 typedef 已定位（base=14747916, stride=88, idx=13981），
    但里面哪个 int32 是 `fieldStart` 仍需**用已知类校准**，不能照抄结构体定义。

判据（每段独立判定，不做跨段推断）：
  段候选 = header 里的 (offset,size) 对。
  对 stride ∈ 8..48（4 的倍数）：
    从段起点沿 stride 读 int32[0] 当 nameIndex，要求连续 N 项满足
    「落进字符串池 + 名字形态像标识符（^[A-Za-z_<][A-Za-z0-9_<>$.:/]*$ 且 2..200 字符）」
  ⇒ 取「连续合法项最多且 N >= 100」的那个 stride，即该段的元素大小。
  类型名形态与字段名形态不同（类型名不许带空格、字段名常是 m_Xxx），所以
  额外打印每段的「名字样本」，供人工/后续脚本区分是哪张表。

用法:
  py -3 scripts/diag/md_segments.py                 # 全部段
  py -3 scripts/diag/md_segments.py --min 500       # 只打印 >=500 项的段
  py -3 scripts/diag/md_segments.py --samples 8     # 每段样本数
"""
import re
import sys
import struct
import argparse

sys.stdout.reconfigure(encoding='utf-8')

MD = r'D:\Azur Lane Assets\files\il2cpp\Metadata\global-metadata.dat'
SANITY = 0xFAB11BAF

# 名字形态：标识符
IDENT = re.compile(r'^[A-Za-z_<$][A-Za-z0-9_<>$]*$')


def hdr_segments(b, size):
    """header = 8 + N*8 的 (offset,size) 对，读到非法或 (0,0) 为止。"""
    segs = []
    off = 8
    while off + 8 <= 1024:
        o, s = struct.unpack_from('<ii', b, off)
        if o < 0 or s < 0 or o > size or o + s > size:
            break
        idx = (off - 8) // 8
        if s > 0:
            segs.append((idx, o, s))
        if s == 0 and o == 0:
            break
        off += 8
    return segs


def find_pool(b, size, segs):
    """字符串池：区间 95%+ 可打印、含大量 \\0、size 最大。"""
    best = None
    for idx, o, s in segs:
        if s < 4096:
            continue
        chunk = b[o:o + min(s, 65536)]
        ratio = sum(1 for c in chunk if 32 <= c < 127 or c == 0) / len(chunk)
        if ratio >= 0.95 and chunk.count(0) > 500:
            if best is None or s > best[2]:
                best = (idx, o, s)
    return best


def name_at(b, pool_o, pool_s, idx, must_start=False):
    """idx 是相对池起点的字节偏移。

    must_start=True 时额外要求 **idx 指向一个字符串的第 0 个字节**（前一字节是 \\0）。
    这条是关键判据：真实的 nameIndex 永远指向串首，而"落在串中间"的偏移会读到片段
    （如 'lizeSocket' / 'ePreviewMode'），那种假象正是把 typedef 段误判成 stride=8 的原因。
    """
    off = pool_o + idx
    if not (pool_o <= off < pool_o + pool_s):
        return None
    if must_start and off != pool_o and b[off - 1] != 0:
        return None
    end = b.find(b'\x00', off, pool_o + pool_s)
    if end < 0 or end - off > 250:
        return None
    try:
        nm = b[off:end].decode('utf-8')
    except Exception:
        return None
    return nm


def score_stride(b, o, s, pool, stride, min_n=100, cap=4000):
    """沿 stride 走，返回连续合法项数与样本名。

    判据三重：① nameIndex 在池内 ② 名字形态像标识符 ③ **指向串首**（must_start）。
    """
    pool_o, pool_s = pool
    n_ok = 0
    names = []
    p = o
    limit = o + s
    while p + 4 <= limit:
        v = struct.unpack_from('<i', b, p)[0]
        if v < 0 or v >= pool_s:
            break
        nm = name_at(b, pool_o, pool_s, v, must_start=True)
        if nm is None or not nm or len(nm) > 200:
            break
        if not IDENT.match(nm):
            break
        n_ok += 1
        if len(names) < cap:
            names.append(nm)
        p += stride
    return n_ok, names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', default=MD)
    ap.add_argument('--min', type=int, default=1, help='只打印连续合法项 >= 该值的段')
    ap.add_argument('--samples', type=int, default=6)
    a = ap.parse_args()

    b = open(a.md, 'rb').read()
    size = len(b)
    sanity, ver = struct.unpack_from('<Ii', b, 0)
    if sanity != SANITY:
        raise SystemExit(f'✗ sanity 0x{sanity:08X}')
    segs = hdr_segments(b, size)
    pool = find_pool(b, size, segs)
    print(f'md = {a.md}  version={ver}  size={size}')
    print(f'header 段 {len(segs)} 个；字符串池 = header#{pool[0]} off={pool[1]} size={pool[2]}\n')
    print(f'{"hdr":>4} {"offset":>10} {"size":>9} | {"stride":>6} {"count":>7} | 样本名')
    print('-' * 120)

    rows = []
    for idx, o, s in segs:
        if s < 64:
            continue
        # 用「该 stride 能走到的项数」而不是「段内可容纳项数」当分母：
        # score_stride 一遇非法就停，所以 n_ok 本身就是连贯长度。
        best = None
        best_by_stride = []
        for stride in range(4, 257, 4):
            n_ok, names = score_stride(b, o, s, (pool[1], pool[2]), stride, cap=a.samples)
            best_by_stride.append((n_ok, stride, names))
            if best is None or n_ok > best[0]:
                best = (n_ok, stride, names)
        if best is None:
            continue
        n_ok, stride, names = best
        if n_ok < a.min:
            continue
        cnt = s // stride
        rows.append((idx, o, s, stride, n_ok, cnt, names))

    for idx, o, s, stride, n_ok, cnt, names in rows:
        sample = ', '.join(names[:a.samples])
        print(f'{idx:>4} {o:>10} {s:>9} | {stride:>6} {cnt:>7} | {sample}')

    print(f'\n真正结构化（连续合法项 >= 段内可容纳项数的一半）的段:')
    for idx, o, s, stride, n_ok, cnt, names in rows:
        if cnt and n_ok >= max(100, cnt // 2):
            print(f'  header#{idx:>3}  off={o:>10}  size={s:>9}  stride={stride:>3}  '
                  f'count={cnt:>6}  (合法 {n_ok})  e.g. {names[:3]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
