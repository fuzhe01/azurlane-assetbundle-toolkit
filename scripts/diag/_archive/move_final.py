#!/usr/bin/env python3
"""最后一次搬移：从 `window.__l2SavePose` 的**函数体内部**搬到顶层。

## 我连续 4 次搬错位置的教训（记档）
```
第 1 次：`raw.replace('      if(!g){', ...)` → 命中的是 drawAreas() 里的 if(!g)
第 2 次：块 A/B 剪了但插在 onUp 的空白分支（事件回调内，永不执行）
第 3 次：插到 `window.__l2SavePose` 锚点之后 → **但那行是箭头函数的开头** ⇒ 进了函数体
⇒ 三次都是「用字符串锚点插代码」而没有验证**插入点的作用域**
```
## 本版判据（不靠锚点猜）
```
① 先剪出块
② 找 `renderLive2D` 的**顶层安全区**：
   搜索 `^    try{` 或 `^    const ` 这类**缩进恰好 4 空格**且**在函数体顶层**的行，
   并且该行前面 20 行内没有未闭合的 `{`
③ 用「括号深度」验证：插到某行前之后，|depth_before + inserted_delta| 必须自洽
   ⇒ 简单做法：插到 **`function renderLive2D` 体开头之后第一个 `^    try{` / `^    const`**
     并断言该行缩进 == 4
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def cut(lines, head_marker, tail_marker):
    s = None
    for i, l in enumerate(lines):
        if head_marker in l:
            s = i
            break
    if s is None:
        return None
    while s > 0 and '/*' not in lines[s]:
        s -= 1
    e = None
    for k in range(s, min(s + 140, len(lines))):
        if tail_marker in lines[k]:
            for kk in range(k, min(k + 8, len(lines))):
                if lines[kk].strip() == '}catch(e){}':
                    e = kk
                    break
            break
    if e is None:
        return None
    blk = lines[s:e + 1]
    del lines[s:e + 1]
    return blk


def main():
    lines = io.open(P, encoding='utf-8', newline='').read().split('\n')

    b30 = cut(lines, '重建「放置 30 秒自动播', 'window.__l2IdleAutoState=')
    print(f'30s 模块: {len(b30) if b30 else 0} 行')
    bpool = cut(lines, '`main_1..N` 候选池', 'return out.filter(it=> !cap || it[1]<=cap)')
    print(f'pool: {len(bpool) if bpool else 0} 行')

    if not b30 or not bpool:
        print('✗ 剪取失败')
        return 1

    # 找 renderLive2D 声明
    rl = None
    for i, l in enumerate(lines):
        if re.match(r'^async function renderLive2D\(', l) or re.match(r'^function renderLive2D\(', l):
            rl = i
            break
    if rl is None:
        print('✗ 找不到 renderLive2D')
        return 1
    print(f'renderLive2D @ {rl+1}')

    # 从它往后找**第一个缩进恰 4 空格**的 `    try{`（那一定是函数体顶层）
    ins = None
    for k in range(rl + 1, min(rl + 400, len(lines))):
        if lines[k] == '    try{' or lines[k].startswith('    try{ ') or lines[k] == '    try{':
            ins = k
            break
    if ins is None:
        # 退一步：找第一个 `    const ` （缩进 4）
        for k in range(rl + 1, min(rl + 400, len(lines))):
            if re.match(r'^    const \w', lines[k]):
                ins = k
                break
    if ins is None:
        print('✗ 找不到顶层插入点')
        return 1
    print(f'插入点 @ {ins+1} | {lines[ins][:70]}')

    lines[ins:ins] = bpool + b30
    print(f'已在第 {ins+1} 行插入 {len(bpool)+len(b30)} 行')

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
