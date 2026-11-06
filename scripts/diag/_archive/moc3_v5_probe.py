#!/usr/bin/env python3
"""探明 moc3 v5 的 section 偏移表真实位置。

## 已知
```
magic  MOC3
byte 4 version = 5   ← Cubism 5，与 v3/v4 布局不同
byte 5.. 前 64 字节几乎全零
文件 8,030,080 字节
```

## 思路
section 表一定是「(size, offset) 对」且 offset 单调递增、最终覆盖整个文件。
⇒ 从 0x40 起扫，找到第一个满足「连续 N 对、offset 递增、最大值 ≈ 文件大小」的位置。
"""
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\Output\Live2D\gaoxiong_7\gaoxiong_7.moc3'


def scan(data):
    n = len(data)
    best = None
    for start in range(0x10, 0x400, 4):
        secs = []
        off = start
        prev_end = 0
        while off + 8 <= n and len(secs) < 64:
            size, soff = struct.unpack_from('<II', data, off)
            # 合理区间：(0, file), offset < file, 且 >= 上一个结束
            if not (0 <= size <= n and 0 <= soff < n):
                break
            if soff < prev_end - 8:
                break
            secs.append((size, soff))
            prev_end = soff + size
            off += 8
        if len(secs) >= 6:
            cover = max(s + z for z, s in secs)
            if cover > n * 0.5:
                score = (len(secs), cover)
                if best is None or score > best[0]:
                    best = (score, start, secs)
    return best


def main():
    data = open(P, 'rb').read()
    n = len(data)
    print('=' * 84)
    print(f'moc3 v5 section 表扫描（文件 {n:,} 字节）')
    print('=' * 84)

    b = scan(data)
    if not b:
        print('✗ 未找到合理的 section 表')
        return 1

    score, start, secs = b
    print(f'\n最佳起点: 0x{start:X}   段数: {len(secs)}   覆盖: {score[1]:,} / {n:,}')
    print(f'\n{"#":>3} {"size":>10} {"offset":>12}  内容预览')
    for i, (size, soff) in enumerate(secs[:16]):
        head = data[soff:soff + 24][:24]
        print(f'{i:>3} {size:>10} {soff:>12}  {head.hex()}  {head[:12]!r}')

    # 若第 1、2、3 段是参数 min/max/default（float32 数组），验证
    print('\n【float32 验证】')
    for i in (1, 2, 3):
        if i >= len(secs):
            continue
        size, soff = secs[i]
        if size % 4:
            print(f'  段{i}: size {size} 不是 4 的倍数')
            continue
        cnt = min(size // 4, 12)
        vals = struct.unpack_from('<%df' % cnt, data, soff)
        print(f'  段{i}: {size} 字节 → {size//4} 个 float，前 {cnt} 个: '
              + ', '.join('%.2f' % v for v in vals))

    return 0


if __name__ == '__main__':
    sys.exit(main())
