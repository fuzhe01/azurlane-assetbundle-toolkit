#!/usr/bin/env python3
"""S596 决策依据：`paramExec` 的 delayMs 能否实现「一次性写入、之后交还曲线」。

## 核心矛盾（决定性）
```
v10（修复前，WF-16 全 19 步绿）：
  touch_idle11 → ButtHeart1 由曲线从 0 渐升到 12
  +3s 时 opacity=**1** ⇒ 心形可见 ✅

v12（我修好 change 路径后，第 9/15 步红）：
  touch_idle11 → change 的 mode=2 绝对写把值**立即置 12**
  然后回落到 3.81（曲线继续推）
  opacity 恒 **0** ⇒ 心形**看不见** ❌
⇒ 我的"修复"让 change 路径对外写值，**打断了曲线原本正确的渐显**
⇒ 而 v10 绿的原因是：change 从未执行，**曲线自己就能产出正确结果**
```

## 关键判断
```
真源 `setTargetValue` 写的是**目标值**，渲染值平滑追踪（live2ddrag.lua:820-830）
产品 `paramExec.put` 是**每帧覆盖渲染值** ⇒ 没有"目标/渲染"两层
⇒ 直接启用 change ⇒ 每帧覆盖 ⇒ 抹掉曲线渐显
⇒ 除非能给 paramExec 加"只写一次 + 之后让路"的语义
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 88)
    print('S596 paramExec 的一次性写入能力')
    print('=' * 88)
    for k in ('delayMs', '_delay', 'delayGate', 'put('):
        print('\n[%s]' % k)
        n = 0
        for i, l in enumerate(lines):
            if k in l:
                print('  L%-6d %s' % (i + 1, l.strip()[:100]))
                n += 1
                if n >= 6:
                    break
    print('')
    print('=' * 88)
    print('⇒ 若 delayMs 存在 ⇒ 可用 "写一次 + delay 到动作结束" 让曲线接管')
    print('⇒ 若不存在 ⇒ 直接启用 change 必然与曲线冲突 ⇒ 应回退')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())