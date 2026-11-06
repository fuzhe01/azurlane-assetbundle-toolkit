#!/usr/bin/env python3
"""§331 补 30s 定时器的「模型加载完成后武装」—— 对应真源 `mainbasepainting.lua:55`。

## 问题（删掉 play() 重排后暴露）
```
审核指出「play() 里重排」是错的（真源无此调用点）⇒ 我删了（§330）
删完后 30s 重排点只剩两处：
  · `_fallbackOnce` 尾部（= OnDisplayWordEnd，:347）
  · 空白点击分支（= TriggerEvent）
⇒ **纯待机状态永远不会启动定时器** ⇒ 实测 `fired=0`、`armed` 未武装

真源还有一处我们漏了：
  `mainbasepainting.lua:55  Load 完成 ⇒ TriggerNextEventAuto()`
⇒ **模型加载完成后就要武装一次**
```

## 本改动
```
在 `renderLive2D` 里「模型就绪、准备进入待机」处补一次 `armIdleAutoTimer()`
定位：`const mdl=await L2M.from(...)`（L2187）之后的**初始化完成点**
⚠️ 不能放在 from() 紧后面 —— 那时 motionManager / state 尚未就绪
⇒ 放在「首次 play('idle') 之后」或「app 启动完成」处
```

## 判据
```
修完：纯待机（不点任何东西）⇒ `armed===true` ⇒ 等 40 秒 ⇒ `fired≥1` 且 log≥1
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

# 锚点：__l2SavePose 定义之前的顶层（那里已确定模型就绪）
OLD = "    /* ═══ 🔴 2026-11-06（§310）`mainIdleGroups()`：`main_1..N` 候选池 ═══"

NEW = (N.join([
    "    /* 🔴 2026-11-06（§331）**模型加载完成后武装 30s 定时器** —— 对应真源 `mainbasepainting.lua:55`",
    "       ## 为什么需要（§330 删掉 play() 重排后暴露的）",
    "       ```",
    "       审核指出「play() 里重排」在真源里没有对应（TriggerNextEventAuto 的 5 个调用点",
    "       :208/:224/:347/:506/:567/:55 都不是「每次 play()」）⇒ 已删（§330）",
    "       删完后 30s 重排点只剩：_fallbackOnce 尾部（=:347）+ 空白点击（=TriggerEvent）",
    "       ⇒ **纯待机状态永远不会启动定时器** ⇒ 实测 fired=0、armed 未武装",
    "       ```",
    "       ## 真源的第三处（我们漏了这个）",
    "       ```",
    "       `mainbasepainting.lua:55  Load 完成 ⇒ TriggerNextEventAuto()`",
    "       ⇒ **模型加载完成后就要武装一次**，不等任何交互",
    "       ```",
    "       ⚠️ 位置：本段在 `mdl = await L2M.from(...)` 与 motionManager 初始化之后，",
    "         此时 `mm` / `state` 已就绪 ⇒ 可以安全武装。",
    "       ⚠️ `armIdleAutoTimer` 定义在前（L~2078）⇒ 本段可直接引用。 */",
    "    try{ armIdleAutoTimer(); }catch(e){}",
    "",
    "    /* ═══ 🔴 2026-11-06（§310）`mainIdleGroups()`：`main_1..N` 候选池 ═══",
]))


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§331' in text:
        print('⊘ 已加')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(OLD)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已加  md5 {before} → {md5(P)}')
    print(f'   armIdleAutoTimer() 调用点: {text.count("armIdleAutoTimer();") + 1}')
    return 0


if __name__ == '__main__':
    sys.exit(main())