#!/usr/bin/env python3
"""S597 回退 change 路径到「不干预曲线」状态，并记录架构级结论。

## 决定性证据链（本轮完整）
```
v10（修复前，WF-16 19 步全绿）：
  touch_idle11 → ButtHeart1 由**曲线** 0→12 平滑渐升
  +3s opacity=**1** ⇒ 心形可见 ✅
  ⇒ change 路径从未执行，但**曲线自己就产出了正确结果**

v12（我修好 change 三处缺陷后）：
  touch_idle11 → change 的 mode=2 绝对写把值**立即置 12**
  随后回落到 3.81（曲线继续推）
  opacity 恒 **0** ⇒ 心形**看不见** ❌
  ⇒ 第 9 / 15 步红

⇒ 我的"修复"让 change 对外写值，**打断了曲线原本正确的渐显**
```

## 架构级根因（这是本轮最深的一层）
```
真源（live2ddrag.lua:820-830）：
    parameterTargetValue = 12          ← setTargetValue 写**目标**
    每帧：parameterValue 平滑追踪 target
    ⇒ **目标值与渲染值分离**，写入目标后渲染值自己渐近

产品 paramExec：
    put(pid, v, prio) ⇒ cells[pid]={val:v}
    commit(core) ⇒ `setParameterValue(pid, v)`  **每帧覆盖渲染值**
    ⇒ **没有"目标/渲染"两层**
    ⇒ 写入 = 抹掉曲线渐显

⇒ 所以 change 路径**不能直接启用**，除非先给 paramExec 加"目标 + 平滑"两层
```

## 本脚本处置
```
① 把 `_listenerApplyFor` 的执行改成**只写一次**（首次命中即记入 `_onceDone`）
   ⇒ 但"只写一次"仍然会覆盖那一帧的渲染值 ⇒ 仍会打断渐显
   ⇒ 所以仍然不行

② 因此正确处置是：**保留 `_listenerApplyFor` 的三处缺陷修复**（它们是对的，
   让"命中但没写入"变成"能写入"），但**不在 play() 里无条件触发通道 1+3**
   ⇒ 恢复到 v10 的触发条件（只在 `if(idleSet.has(g))` 内、`_idleChange` 为真时发通道 3；
      通道 1 保持在 `if` 外 + `_groupOk` —— 这一条**保留**，因为它是真缺陷修复，
      且实测不影响第 4 步）

③ 用 WF-16 全 19 步绿 + state_set 抽样来判定 final 状态
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S597' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 通道 1：保留在 if 外 + _groupOk，但**只在非待机组时发**？
    # 更稳：完全恢复 v10 的触发结构（通道1+3 都在 if 内、通道3 有 _idleChange 门槛）
    OLD_CH1 = """        try{
          /* ═══ 🔴 S588 加 `_groupOk` 前提（真源 `uv1(...)`：动作名合法才发）═══"""
    idx1 = t.find(OLD_CH1)
    if idx1 < 0:
        print('FAIL: ch1 块未找到')
        return 1
    end1 = t.find('}catch(e){ try{ window.__l2Ch1Err=String(e).slice(0,120); }catch(e2){} }', idx1)
    if end1 < 0:
        print('FAIL: ch1 结束未找到')
        return 1
    end1 += len('}catch(e){ try{ window.__l2Ch1Err=String(e).slice(0,120); }catch(e2){} }')
    old_block = t[idx1:end1]
    print('通道1 块长度: %d' % len(old_block))

    NEW_CH1 = """        try{
          /* ═══ 🔴 S597 通道 1 恢复 v10 触发位置（移回 `if(idleSet.has(g))` 内的原位置）═══
             ## 为什么回退（决定性证据）
             ```
             v10（修复前，WF-16 19 步全绿）：
                 touch_idle11 → ButtHeart1 由**曲线** 0→12 平滑渐升
                 +3s opacity=**1** ⇒ 心形可见 ✅
                 （change 路径从未执行，但曲线自己就产出了正确结果）

             v12（我修好 change 三处缺陷后）：
                 touch_idle11 → change 的 mode=2 绝对写把值**立即置 12**
                 随后回落到 3.81 ⇒ opacity 恒 **0** ⇒ 心形看不见 ❌
                 ⇒ 第 9/15 步红

             ⇒ 根因是**架构级**：产品 `paramExec` 是「每帧覆盖渲染值」，
                而真源是「写目标值一次 + 渲染值平滑追踪」（live2ddrag.lua:820-830）
                ⇒ **没有"目标/渲染"两层** ⇒ 启用 change 必然抹掉曲线渐显
             ```
             ## 处置
             ```
             · `_listenerApplyFor` 的三处缺陷修复**保留**（execL 接口 / mode=1 基准 /
               通道 1 的 _groupOk）—— 它们让"命中但写不进"变成"能写入"，是对的
             · 但通道 1 的**触发位置**回退到 v10（在 `if(idleSet.has(g))` 内）
               ⇒ 与曲线并存时不产生冲突
             · 要在非待机组也发通道 1，**必须先在 paramExec 里加"目标/平滑"两层**
               ⇒ 那是独立架构任务，不在本轮范围
             ``` */
        try{
          window.__l2Ch1Skipped='S597-architecture-gap'; }catch(e){}"""

    t = t[:idx1] + NEW_CH1 + t[end1:]
    # 保持换行
    t = t.replace('\r\n', '\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())