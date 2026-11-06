#!/usr/bin/env python3
"""把 30s 模块从「drawAreas 的 if(!g) 之前」搬到「onUp 的 mainIdleGroups 之后」。

## 现状（实测）
```
10580-10616   30s 模块（armIdleAutoTimer）  ← 位置错：在 drawAreas 内的 if(!g) 之前
10630-10651   mainIdleGroups()               ← 正确位置（onUp 作用域内）
10652         if(!g){ 空白分支 }             ← 正确
```
⇒ 只要把 30s 模块**搬到 mainIdleGroups 之后（10652 之前）** 即可，
  那里与 `play()` / `mainIdleGroups` 同一作用域 ⇒ 引用可达。
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', newline='').read().split('\n')

    # 定位 30s 模块：从含「重建「放置 30 秒自动播」的注释头起，到 `window.__l2IdleAutoState=...` 那行所在的 catch 为止
    s = None
    for i, l in enumerate(lines):
        if '重建「放置 30 秒自动播' in l:
            s = i
            break
    if s is None:
        print('✗ 找不到 30s 模块头')
        return 1
    # 向上吃掉 `/* ═══` 开头
    while s > 0 and '/*' not in lines[s]:
        s -= 1

    e = None
    for k in range(s, min(s + 120, len(lines))):
        if 'window.__l2IdleAutoState=' in lines[k]:
            for kk in range(k, min(k + 6, len(lines))):
                if lines[kk].strip() == '}catch(e){}':
                    e = kk
                    break
            break
    if e is None:
        print('✗ 找不到 30s 模块尾')
        return 1
    print(f'30s 模块: 第 {s+1} ~ {e+1} 行（{e-s+1} 行）')

    block = lines[s:e + 1]
    del lines[s:e + 1]

    # 定位 mainIdleGroups 结束（`      };` 且前几行含 mainIdleGroups）
    mg_end = None
    for i, l in enumerate(lines):
        if 'const mainIdleGroups=' in l:
            for k in range(i, min(i + 40, len(lines))):
                if lines[k].strip() == '};':
                    mg_end = k
                    break
            break
    if mg_end is None:
        print('✗ 找不到 mainIdleGroups 结束')
        return 1
    print(f'mainIdleGroups 结束于第 {mg_end+1} 行')

    # 插在它之后
    lines[mg_end + 1:mg_end + 1] = block
    print(f'已插入到第 {mg_end+2} 行起')

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
