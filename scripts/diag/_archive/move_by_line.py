#!/usr/bin/env python3
"""按**行号区间**剪出 pool + 30s，搬到 renderLive2D 顶层（不靠字符串锚点）。

## 我此前 4 次搬错的共同原因
```
我一直用「字符串标记」找位置，而同一标记在文件里出现多次
⇒ 每次命中都在不同作用域（drawAreas 内 / onUp 内 / __l2SavePose 箭头函数内）
```
## 本版做法
```
① 用**行号**精确剪：从 `mainIdleGroups` 的注释头行 到 30s 模块的 `}catch(e){}` 尾行
② 用**括号深度**找 renderLive2D 的顶层：从函数声明起逐行累加 depth，
   在 depth==1 且该行缩进==4 的位置插入（depth==1 = 正好在函数体顶层）
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', newline='').read().split('\n')

    # ① 定位剪取区间
    s = None
    for i, l in enumerate(lines):
        if '`main_1..N` 候选池' in l:
            s = i
            break
    if s is None:
        print('✗ 找不到 pool 注释头')
        return 1
    while s > 0 and '/*' not in lines[s]:
        s -= 1

    e = None
    for i, l in enumerate(lines):
        if 'window.__l2IdleAutoState=' in l:
            for kk in range(i, min(i + 8, len(lines))):
                if lines[kk].strip() == '}catch(e){}':
                    e = kk
                    break
            break
    if e is None:
        print('✗ 找不到 30s 模块尾')
        return 1

    blk = lines[s:e + 1]
    print(f'剪取区间: 第 {s+1} ~ {e+1} 行（{len(blk)} 行）')
    print(f'  首: {blk[0].strip()[:70]}')
    print(f'  末: {blk[-1].strip()[:70]}')
    del lines[s:e + 1]

    # ② 找 renderLive2D 的顶层插入点（括号 depth==1 且缩进 4）
    rl = None
    for i, l in enumerate(lines):
        if re.match(r'^\s*(?:async\s+)?function renderLive2D\s*\(', l):
            rl = i
            break
    if rl is None:
        print('✗ 找不到 renderLive2D')
        return 1
    print(f'renderLive2D @ {rl+1}')

    depth = 0
    ins = None
    started = False
    for k in range(rl, min(rl + 800, len(lines))):
        d0 = depth
        depth += lines[k].count('{') - lines[k].count('}')
        if not started and lines[k].count('{'):
            started = True
        # 在 depth 从 1 回到 1 的边界之后找缩进 4 的行
        if started and depth == 1 and k > rl + 2:
            nxt = lines[k + 1] if k + 1 < len(lines) else ''
            if nxt.startswith('    ') and not nxt.startswith('     '):
                ins = k + 1
                break
    if ins is None:
        print('✗ 找不到 depth==1 的顶层位置')
        return 1
    print(f'插入点 @ {ins+1} | 上一行: {lines[ins-1].strip()[:60]}')
    print(f'           下一行: {lines[ins].strip()[:60]}')

    lines[ins:ins] = blk
    print(f'已插入 {len(blk)} 行到第 {ins+1} 行')

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
