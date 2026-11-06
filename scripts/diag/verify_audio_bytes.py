#!/usr/bin/env python3
"""§377 音频产物四道硬判据（审核建议，替代不可用的 ffprobe）。

## 为什么不用 ffprobe
```
审核实测：**ffprobe 在本机不可用**
⇒ 改用「不依赖解码器」的字节级判据，更硬且更轻
```

## 四道判据（按硬度排序）
```
① 【最硬】0 字节普查       : 全库 `*.ogg` 长度为 0 的必须 **0 个**
   ⇒ 0 字节 = 100% 不可播（无需解码）
   ⇒ 审核实测曾有 6 个（进程被杀时写到一半，时间戳聚成 3 次中断，间隔 <72ms）

② 【硬】最小体积           : min(size) > **1024 B**
   ⇒ 排除空文件/截断文件（正常 ogg 中位数 60274 B）

③ 【硬】ogg 魔数           : 每个文件前 4 字节必须 `OggS`（0x4F 0x67 0x67 0x53）
   ⇒ 纯字节读，无需解码器；能抓「大小正常但内容损坏」的文件

④ 【软，可选】浏览器端到端 : 抽 3 个 `<audio>` 加载并等 `canplaythrough`
   ⇒ 最贴近用户，但成本高；本脚本只做 ①②③（字节级）
```

## 判据
```
四条全过 ⇒ 音频产物可信
任一条红 ⇒ 精确列出文件名
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
AUDIO = os.path.join(ROOT, 'Output', 'Audio')
MAGIC = b'OggS'
MIN_SIZE = 1024


def main():
    if not os.path.isdir(AUDIO):
        print(f'✗ 目录不存在: {AUDIO}')
        return 2

    total = 0
    zero = []
    too_small = []
    bad_magic = []
    sizes = []

    for dirpath, _dn, fns in os.walk(AUDIO):
        for fn in fns:
            if not fn.lower().endswith('.ogg'):
                continue
            fp = os.path.join(dirpath, fn)
            try:
                sz = os.path.getsize(fp)
            except Exception:
                continue
            total += 1
            sizes.append(sz)
            if sz == 0:
                zero.append(fp)
                continue
            if sz <= MIN_SIZE:
                too_small.append((fp, sz))
            try:
                with open(fp, 'rb') as f:
                    head = f.read(4)
                if head != MAGIC:
                    bad_magic.append((fp, head))
            except Exception:
                bad_magic.append((fp, b'(read-err)'))

    sizes.sort()
    med = sizes[len(sizes) // 2] if sizes else 0

    print('=' * 76)
    print('§377 音频产物四道硬判据')
    print('=' * 76)
    print(f'  ogg 文件总数   : {total}')
    print(f'  体积中位数     : {med} B    最小: {sizes[0] if sizes else 0} B   最大: {sizes[-1] if sizes else 0} B')

    ok = True
    print(f'\n① 0 字节普查       : {len(zero)} 个  '
          f'{"✅" if not zero else "❌"}')
    for fp in zero[:8]:
        print(f'     {os.path.relpath(fp, ROOT)}')
    ok = ok and not zero

    print(f'② 最小体积 > {MIN_SIZE:5d} : min={sizes[0] if sizes else 0} B  '
          f'{"✅" if (sizes and sizes[0] > MIN_SIZE) else "❌"}'
          f'（{len(too_small)} 个 ≤ {MIN_SIZE}）')
    for fp, sz in too_small[:8]:
        print(f'     {os.path.relpath(fp, ROOT)}  {sz} B')
    ok = ok and (bool(sizes) and sizes[0] > MIN_SIZE)

    print(f'③ ogg 魔数 OggS    : {len(bad_magic)} 个不符  '
          f'{"✅" if not bad_magic else "❌"}')
    for fp, head in bad_magic[:8]:
        print(f'     {os.path.relpath(fp, ROOT)}  head={head!r}')
    ok = ok and not bad_magic

    print('\n' + '=' * 76)
    print('✅ 四道判据全过（字节级可信）' if ok else '❌ 有判据未过，见上')
    print('=' * 76)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())