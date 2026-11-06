#!/usr/bin/env python3
"""§331b 把「加载后武装」从 L1995 移到 `armIdleAutoTimer` **定义之后**。

## 事故（本轮实测）
```
我把它插在 L1995，而 `function armIdleAutoTimer(){` 在 L2097
⇒ 函数声明虽提升，但函数体里的 `let _idleAutoTimer`（L2075）在 **TDZ**
⇒ `if(_idleAutoTimer){...}` 抛 ReferenceError ⇒ 被外层 `try{...}catch(e){}` **吞掉**
⇒ 表现：armed 恒 false、fired 恒 0 —— 完全静默
```

**⇒ 这是本项目第 N 次 TDZ。判据：`let/const` 的引用点必须在**定义行之后**，
   函数声明提升只能解决 `function` 本身，不能解决函数体捕获的 `let`。**

## 修法
```
删掉 L1995 那一处（连注释一起）
在 `window.__l2ArmIdleAuto=armIdleAutoTimer;`（出口注册）之后补一次
⇒ 那里 `_idleAutoTimer` 已初始化（L2075 在前）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

# 要删的块（§331 加的那段，含注释）
DEL_OLD = N.join([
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
])

DEL_NEW = "    /* ═══ 🔴 2026-11-06（§310）`mainIdleGroups()`：`main_1..N` 候选池 ═══"

# 新插入点：出口注册之后（那里 _idleAutoTimer 已初始化）
ADD_OLD = "    try{ window.__l2ArmIdleAuto=armIdleAutoTimer; }catch(e){}"
if ADD_OLD not in io.open(P, encoding='utf-8', newline='').read():
    # 实际写法是块内的 try{
    ADD_OLD = N.join([
        "      window.__l2ArmIdleAuto=armIdleAutoTimer;",
    ])

ADD_NEW = N.join([
    "      window.__l2ArmIdleAuto=armIdleAutoTimer;",
    "      /* 🔴 2026-11-06（§331b）**加载完成后武装一次**（真源 `mainbasepainting.lua:55 Load 完成 ⇒ TriggerNextEventAuto`）",
    "         ## 为什么放在这里（不放 L1995）—— 本轮实测的 TDZ 事故",
    "         ```",
    "         我先放在 L1995，而 `function armIdleAutoTimer(){` 在 L2097",
    "         函数声明虽提升，但函数体里的 `let _idleAutoTimer`（L2075）在 **TDZ**",
    "         ⇒ `if(_idleAutoTimer){...}` 抛 ReferenceError ⇒ 被外层 `catch(e){}` **吞掉**",
    "         ⇒ 表现：armed 恒 false、fired 恒 0 —— **完全静默**",
    "         ```",
    "         ⇒ 判据（已进技能）：`let/const` 的引用点必须在**定义行之后**；",
    "            函数声明提升只解决 `function` 本身，不解决它捕获的 `let`。",
    "         ⚠️ 现在这一行在出口注册块内，此时 `_idleAutoTimer`(L2075) 早已初始化。 */",
    "      try{ armIdleAutoTimer(); }catch(e){}",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§331b' in text:
        print('⊘ 已修')
        return 0
    if DEL_OLD not in text:
        print('✗ 待删块不存在')
        return 1
    if ADD_OLD not in text:
        print('✗ 插入点不存在')
        return 1
    n = text.count(ADD_OLD)
    if n != 1:
        print(f'✗ 插入点出现 {n} 次')
        return 1
    text = text.replace(DEL_OLD, DEL_NEW, 1)
    text = text.replace(ADD_OLD, ADD_NEW, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已重定位  md5 {before} → {md5(P)}')
    # 核对顺序
    ls = text.split('\n')
    fn = next(i for i, l in enumerate(ls) if 'function armIdleAutoTimer' in l)
    call = [i for i, l in enumerate(ls) if 'armIdleAutoTimer();' in l and '§' not in l]
    print(f'   定义 L{fn+1}；调用点 L{[c+1 for c in call]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())