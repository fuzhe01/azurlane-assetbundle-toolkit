#!/usr/bin/env python3
"""修 §311 引入的回归：state_sets pin 在「当前组曲线含该参数」时**让路**（不管是否在动作中）。

## 回归现象（WF-16 第 15 步）
```
ButtHeart1 播完 touch_idle11（末值 12）→ 回 idle → +2.5s 仍是 12
判据要求：播完 2.5s 后 **不能等于**终值
run64（改动前）通过，改动后失败 ⇒ 我引入的回归
```

## 根因（两层）
```
① 语义层：`actionStatePins` 的既有规则是「表里没有该参数 ⇒ 保留上一个 pin」（L2253）
   ⇒ ButtHeart1 在 idle 没被表态 ⇒ 保留 12 ⇒ 心形永久存在
② 落点层：改动前写在 beforeModelUpdate（不进快照）⇒ 帧末 loadParameters
   恢复成 idle 曲线的值（idle 曲线**含** ButtHeart1=0）⇒ 看起来"松开"
   ⇒ **改动前那个"通过"是靠快照机制意外洗掉 pins，不是真的对**
   改动后进了快照 ⇒ pins 真的生效 ⇒ **暴露了语义缺陷**
```

## 修法（只动 state_sets pin，不动装扮 pin）
```
现状 (L8450):  if(inAction && _curveSet && _curveSet.has(k)) continue;
改成:          if(_curveSet && _curveSet.has(k)) continue;
           即：**当前组曲线含该参数 ⇒ pin 让路**（不限动作中）

为什么安全：装扮 pin 走另一条通道（`__costumePinsByModel` / P_COSTUME=40，L8460），
            **不经过这里** ⇒ ShoseOff 之类的玩家开关不受影响 ⇒ 「一只鞋」的修复保住。
```

## 数据支撑（`motion_curve_sets.json` / ougen_8）
```
待机组          ButtHeart1 在曲线里?
idle            **True**   ← 含 ⇒ 让路 ⇒ 归 0（修好）
idle2/3/9       False      ← 不含 ⇒ 保留 pin（跨状态保留，符合原设计意图）
touch_idle11    True       ← 播的时候让路 ⇒ 曲线跑 0→12
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = """            if(inAction && _curveSet && _curveSet.has(String(k))){"""
NEW = """            /* 🔴 2026-11-06（§312）**让路条件去掉 `inAction`**
               ## 为什么（§311 落点改动暴露的语义缺陷）
               ```
               原条件只在动作中让路 ⇒ 播完回 idle 后 pins 恢复权威
               ⇒ ButtHeart1 保留 12 ⇒ 心形永久存在（WF-16 第15步实测）
               而 idle 曲线**含** ButtHeart1=0 ⇒ 曲线本可把它归 0，被 pin 压住
               ```
               ## 改动前为什么测试是"通过"的（重要）
               ```
               写在 beforeModelUpdate ⇒ 不进快照 ⇒ 帧末 loadParameters
               恢复成 idle 曲线的值 ⇒ pins 被**意外洗掉** ⇒ 看起来"松开"
               ⇒ 那个通过是**假绿**，不是真的对
               ```
               ## 为什么这样改是安全的
               ```
               装扮 pin 走另一条通道（`__costumePinsByModel` / P_COSTUME=40，下面 L8460）
               **不经过本行** ⇒ ShoseOff/Stock 等玩家开关不受影响 ⇒ §311 的修复保住
               ```
               ## 数据（motion_curve_sets.json / ougen_8）
               ```
               待机组        ButtHeart1 在曲线里?   ⇒ 行为
               idle          True                  ⇒ 让路 ⇒ 归 0 ✅
               idle2/3/9     False                 ⇒ 保留 pin（跨状态保留，原设计意图）
               touch_idle11  True                  ⇒ 让路 ⇒ 曲线跑 0→12
               ``` */
            if(_curveSet && _curveSet.has(String(k))){"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if NEW in text:
        print('⊘ 已改过')
        return 0
    if OLD not in text:
        print('✗ 找不到锚点')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())