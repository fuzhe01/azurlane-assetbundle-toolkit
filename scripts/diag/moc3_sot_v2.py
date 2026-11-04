#!/usr/bin/env python3
"""按**实测发现的真实 SOT 索引**解析 moc3 参数值域。

## 实测发现（`moc3_sot_ranges.py` + 段长度扫描，gaoxiong_7）
```
SOT 共 152 项非零，严格递增。
段长度 len/4：
  [ 0] 64      ← 头部元信息（4×64 名字？或别的）
  [ 1] 16
  [ 2] 220
  [ 3] 1764
  [ 4..9] 112 × 6 段
  [10] 1536
  [11] 12288 = 768 × 16
  [12..18] 768 × 7 段   ← ★ 连续 7~8 段都是 768 个 float
  [19] 416
```

**⇒ 参数个数 = 768**（`len/4=768` 连续出现 8 次，是 float 数组的典型特征）。
**⇒ `SOT[12]` 起才是参数数组。**

## 索引对应（按 py-moc3 的 section 顺序与实测长度对齐）
```
index 12  参数 min        (768 float)
index 13  参数 max        (768 float)
index 14  参数 default    (768 float)
```
⚠️ 三个数组长度都一样，无法靠长度区分谁是 min/max。**必须靠内容判据**：
   min 数组逐项 <= max 数组逐项（对全部 768 项成立）。
   本脚本对 12/13/14 的**全部排列**做这个检验，唯一通过的那个才是真解。

## 参数名表
从 `SOT[0]`（len=256，即 4×64）显然不够 768 项。
⇒ 名字表在别处。用「字符串池 + 等间距」定位：前一轮找到 342 个 `Param*`/`Part*`，
   其中有一块 200 项、间距 64 —— 但那不是全部。
⇒ 本脚本先只解决**值域**（T12 判据只需要 lo/hi，不需要名字与下标的映射吗？需要）。
   ⇒ 名字映射用另一条路：**用运行时 `getParameterIndex` 的顺序**做对照 —— 但那又要浏览器。
```

## 本脚本的务实做法
1. 用排列检验定出 min/max/default 三段的真实索引
2. 名字表：扫全文件所有 64 字节对齐的字符串块，按出现顺序排列
3. **自验证**：与浏览器实测（`Touch_drag21=[0,6]`）对照
"""
import itertools
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')
SOT_OFF = 0x40


def load(path):
    data = open(path, 'rb').read()
    n = len(data)
    sot = [struct.unpack_from('<I', data, SOT_OFF + i * 4)[0] for i in range(160)]
    sot = [v for v in sot if 0 < v < n]
    return data, n, sot


def seg_len(sot, i, n):
    a = sot[i]
    b = sot[i + 1] if i + 1 < len(sot) else n
    return b - a, a


def find_param_triplet(data, n, sot):
    """找连续三段，长度都等于 4×N（N 为参数个数），且满足 min<=max 排列。"""
    cands = []
    for i in range(len(sot) - 3):
        l0, _ = seg_len(sot, i, n)
        l1, _ = seg_len(sot, i + 1, n)
        l2, _ = seg_len(sot, i + 2, n)
        if l0 % 4 or l1 % 4 or l2 % 4:
            continue
        if l0 != l1 or l1 != l2:
            continue
        np = l0 // 4
        if np < 10:
            continue
        cands.append((i, np))

    print(f'  等长三段候选: {len(cands)} 组')
    for i, np in cands[:8]:
        print(f'    SOT[{i}..{i+2}]  每段 {np} 个 float')

    # 对每组做 min<=max 的排列检验
    for i, np in cands:
        offs = []
        for k in range(3):
            _, o = seg_len(sot, i + k, n)
            offs.append(o)
        arrs = [struct.unpack_from('<%df' % np, data, o) for o in offs]

        # 三段的 6 种排列，找哪一对 (A,B) 满足 A<=B 的比例最高
        best = None
        for a_i, b_i in itertools.permutations(range(3), 2):
            A, B = arrs[a_i], arrs[b_i]
            ok = sum(1 for x, y in zip(A, B) if x <= y)
            ratio = ok / np
            if best is None or ratio > best[0]:
                best = (ratio, a_i, b_i)
        print(f'    SOT[{i}]: 最佳 min/max 排列 = ({best[1]}→{best[2]}) '
              f'满足率 {best[0]*100:.1f}%')
        if best[0] > 0.98:
            return {'sot_index': i, 'n_param': np, 'offset': offs,
                    'arrs': arrs, 'min_i': best[1], 'max_i': best[2]}
    return None


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
    p = os.path.join(L2D, model, '%s.moc3' % model)
    print('=' * 90)
    print(f'{model}.moc3 —— SOT 实测索引解析')
    print('=' * 90)

    data, n, sot = load(p)
    print(f'  文件 {n:,} 字节，SOT 有效 {len(sot)} 项')

    r = find_param_triplet(data, n, sot)
    if not r:
        print('\n✗ 没找到满足 min<=max 的等长三段')
        return 1

    np_ = r['n_param']
    mn = r['arrs'][r['min_i']]
    mx = r['arrs'][r['max_i']]
    print(f'\n【选定】SOT[{r["sot_index"]}..{r["sot_index"]+2}]  {np_} 个参数')
    print(f'  min 段 = arrs[{r["min_i"]}]   max 段 = arrs[{r["max_i"]}]')
    print(f'  前 6 项:')
    for i in range(min(6, np_)):
        print(f'    {i:>4}  min={mn[i]:>9.3f}  max={mx[i]:>9.3f}')

    # 名字表：找 64 字节对齐、连续项数 = np 的块
    print(f'\n【名字表搜索】需要 {np_} 项 × 64 字节')
    best_blk = None
    for i in range(len(sot) - 1):
        l0, o0 = seg_len(sot, i, n)
        if l0 == np_ * 64:
            best_blk = (i, o0, l0)
            break
    if best_blk:
        i, o, l = best_blk
        print(f'  找到 SOT[{i}]  len={l} = {np_}×64')
        names = []
        for k in range(np_):
            raw = data[o + k * 64: o + (k + 1) * 64]
            names.append(raw.split(b'\x00')[0].decode('utf-8', 'ignore'))
        print(f'  前 6 名: {names[:6]}')
        for tgt in ('Touch_drag21', 'Touch_drag19', 'Touch_drag20'):
            if tgt in names:
                k = names.index(tgt)
                print(f'  {tgt}: i={k} min={mn[k]:.3f} max={mx[k]:.3f}  ← 实测应为 [0,6]/[0,1]/[0,1]')
            else:
                print(f'  {tgt}: 不在名字表')
    else:
        print('  ✗ 没有长度 = np×64 的段')
        # 列出所有 len/64 的段
        print('  各段 len/64:')
        for i in range(min(20, len(sot) - 1)):
            l, _ = seg_len(sot, i, n)
            print(f'    SOT[{i}] len={l}  len/64={l/64:.1f}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
