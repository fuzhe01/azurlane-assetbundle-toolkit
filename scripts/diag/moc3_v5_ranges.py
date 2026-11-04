#!/usr/bin/env python3
"""用「Param* 字符串聚集区」反推 moc3 v5 的参数名表位置与值域。

## 思路（不依赖 section 表）
1. 扫描全文件找 `Param\\0` 形态的字符串起点
2. 这些字符串必然**等间距**排列（Cubism 用定长或连续存放）
3. 从它们的间距推断「参数名表」的起始与项数
4. **值域 min/max 是 float 数组，其项数 = 参数个数**
   ⇒ 在文件里找「长度为 参数个数 × 4 字节、且数值单调且都是有限 float」的块

## 判据（必须先验证自己）
用已知真值对照：`gaoxiong_7` / `Touch_drag21` 的运行时值域是 `[0, 6]`（前面浏览器实测）。
若离线解析出的值与之不符 ⇒ 解析错，不许用。
"""
import collections
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def find_param_strings(data, limit=3_000_000):
    """找 `Param...\0` 的起点（含中文参数名不可读，但 Param* 都 ASCII）"""
    hits = []
    for m in re.finditer(rb'(Param|Part)[A-Za-z0-9_]{1,60}\x00', data[:limit]):
        hits.append((m.start(), m.group()[:-1].decode('latin-1')))
    return hits


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
    p = os.path.join(L2D, model, '%s.moc3' % model)
    data = open(p, 'rb').read()
    n = len(data)
    print('=' * 88)
    print(f'{model}.moc3   {n:,} 字节')
    print('=' * 88)

    hits = find_param_strings(data)
    print(f'\n【1】`Param*`/`Part*` 字符串 {len(hits)} 个')

    # 聚集区：找连续 20 个以上、间距稳定
    if not hits:
        print('  ✗ 没找到')
        return 1

    starts = [h[0] for h in hits]
    gaps = [starts[i + 1] - starts[i] for i in range(len(starts) - 1)]
    gapc = collections.Counter(gaps)
    print(f'\n【2】相邻间距 TOP 6: {gapc.most_common(6)}')

    # 用最常见间距，找出「等间距序列」的起点
    if gapc:
        g, cnt = gapc.most_common(1)[0]
        print(f'\n【3】最常见间距 {g}（出现 {cnt} 次）→ 按此序列找块')
        seq_start = None
        seq_len = 0
        best = (0, None)
        i = 0
        while i < len(starts) - 1:
            if starts[i + 1] - starts[i] == g:
                j = i
                while j < len(starts) - 1 and starts[j + 1] - starts[j] == g:
                    j += 1
                run = j - i + 1
                if run > best[0]:
                    best = (run, i)
                i = j + 1
            else:
                i += 1
        seq_len, seq_idx = best
        if seq_len >= 5:
            seq_start = starts[seq_idx]
            print(f'  最长等间距块: {seq_len} 项，起始 0x{seq_start:X}')
            print(f'  首项名: {hits[seq_idx][1]!r}')

    # 值域：找 float 数组块。参数个数 n_param，min/max 各 n_param*4 字节
    # 用「等间距块长度」估 n_param
    if seq_start is not None:
        n_param = seq_len
        print(f'\n【4】按 {n_param} 个参数找 min/max float 块')
        need = n_param * 4
        cands = []
        for off in range(0, n - need, 4):
            vals = struct.unpack_from('<%df' % n_param, data, off)
            finite = [v for v in vals if v == v and abs(v) < 1e9]
            if len(finite) != n_param:
                continue
            # min 数组特征：全 <= 0 或全 < max；且不全为 0
            if all(abs(v) < 1e-9 for v in vals):
                continue
            # 与下一个 need 字节块比较：若 vals[i] <= next[i] 全成立 ⇒ 是 min/max 对
            if off + need * 2 > n:
                continue
            vals2 = struct.unpack_from('<%df' % n_param, data, off + need)
            if all(v == v and abs(v) < 1e9 for v in vals2):
                if sum(1 for a, b in zip(vals, vals2) if a <= b) >= n_param * 0.9:
                    cands.append((off, vals, vals2))
        print(f'  候选 min/max 块: {len(cands)}')
        for off, mn, mx in cands[:3]:
            print(f'    0x{off:X}: min[0..4]={[round(x,2) for x in mn[:5]]} '
                  f'max[0..4]={[round(x,2) for x in mx[:5]]}')

        # 与已知真值对照：找 Touch_drag21 的下标
        if cands:
            off, mn, mx = cands[0]
            # 用名字表反查下标
            names = []
            for k in range(n_param):
                raw = data[seq_start + k * g: seq_start + (k + 1) * g]
                names.append(raw.split(b'\x00')[0].decode('latin-1'))
            print(f'\n【5】名字表前 6: {names[:6]}')
            for tgt in ('Touch_drag21', 'Touch_drag19', 'Touch_drag20'):
                if tgt in names:
                    i = names.index(tgt)
                    print(f'  {tgt}: i={i}  lo={mn[i]:.3f} hi={mx[i]:.3f}   ← 应与浏览器实测 [0, 6] 对照')
                else:
                    print(f'  {tgt}: 名字表里没有')

    return 0


if __name__ == '__main__':
    sys.exit(main())
