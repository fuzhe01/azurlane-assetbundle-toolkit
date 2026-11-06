#!/usr/bin/env python3
"""§343c 修正 §343b 的错位插入：rearm 被插进了 `ignore_react` 判定函数（L3360）。

## 事故（本轮）
```
§343b 找 `if(relDown){` 时命中的是 **L3365**（在 `ignore_react` 判定函数里）
而目标是 **L10894**（`onUp` 里的那一个）
⇒ rearm 被插进了每帧都跑的判定函数 ⇒ 又是「每帧重排」⇒ 定时器永不触发
```
**⇒ 教训：`if(relDown){` 全文件有 4 处（L3365 / L10560 / L10894 / L11348），
   脚本必须按 「onUp 函数体内」定位，不能只按字符串找第一处。**

## 修法
```
① 从 L3360 删掉那 5 行
② 插到 L10894（onUp 里）之前 —— 用 `const onUp=e=>{` 定位，往后找第一个 if(relDown)
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

NOTE = [
    "/* §343 拖拽/缩放结束 ==> 重排 30s（真源 mainbasepainting.lua:506 EnableOrDisableMove(false)）",
    "   必须在**所有提前 return 之前** —— 原位置之前挡着 6 个 return：",
    "   downFired / dragDown / splitDown / slider / toggleState / !dragging / wasPan",
    "   （L10884 给 relRelease 写过同样判据，我这次漏了） */",
    "try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§343c' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ① 删掉错位那 5 行（从 §343 注释头到调用行）
    si = None
    for i, l in enumerate(lines):
        if '§343 拖拽/缩放结束' in l:
            si = i
            break
    if si is None:
        print('✗ 找不到 §343 段')
        return 1
    ei = None
    for k in range(si, min(si + 8, len(lines))):
        if '__l2ArmIdleAuto&&window.__l2ArmIdleAuto()' in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到 §343 调用行')
        return 1
    print(f'删除错位段 L{si+1}~L{ei+1}')
    del lines[si:ei + 1]

    # ② 找 onUp 函数体
    onup = None
    for i, l in enumerate(lines):
        if 'const onUp=e=>{' in l:
            onup = i
            break
    if onup is None:
        print('✗ 找不到 const onUp')
        return 1
    # 在 onUp 之后找第一个 if(relDown){
    t = None
    for k in range(onup, min(onup + 40, len(lines))):
        if lines[k].lstrip().startswith('if(relDown){'):
            t = k
            break
    if t is None:
        print('✗ onUp 内找不到 if(relDown){')
        return 1
    ind = len(lines[t]) - len(lines[t].lstrip())
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'onUp L{onup+1} ⇒ 插入点 L{t+1}（缩进 {ind}）')

    block = [(' ' * ind + s) + tail for s in NOTE]
    block[0] = (' ' * ind + NOTE[0] + '   [§343c]') + tail
    lines[t:t] = block

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} -> {md5(P)}')
    # 核对位置
    L2 = out.split('\n')
    for i, l in enumerate(L2):
        if '§343c' in l:
            print(f'   新位置 L{i+1}（onUp 在 L{onup+1}）')
            break
    return 0


if __name__ == '__main__':
    sys.exit(main())