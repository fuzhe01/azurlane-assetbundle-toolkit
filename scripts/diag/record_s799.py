#!/usr/bin/env python3
"""S799 记录 S789-S798：Ticker.shared 根因（实测闭合）+ 我/审核双方错误。

## 🔴 最终根因（S791-S798 逐段实测，全部闭合）
```
① vendor `onTickerUpdate()`: this.update(tickerRef.shared.deltaMS)
   ⇒ Live2D 用 **`PIXI.Ticker.shared`**，不是 app.ticker
② vendor `update(dt)`: this.elapsedTime += dt
③ vendor `_render()`: this.internalModel.update(this.deltaTime, this.elapsedTime)
④ vendor `InternalModel.update(dt, now)`: now /= 1e3 → motionManager.update(coreModel, now)

S793 实测 Ticker.shared: deltaMS=100（恒定）/ minFPS=10 / _maxElapsedMS=100
S792 实测: 每帧 now 增量 **0.1000**（恒定） vs 真实 **0.5642** ⇒ 比值 **0.1815**（慢 5.5 倍）
```

## 二、PIXI 源码核实（S798，逐字提取）
```js
ot.TARGET_FPMS = .06                                     // @93362
this._maxElapsedMS = 100                                 // Ticker 默认
minFPS setter:                                            // @97227
  var e = Math.min(this.maxFPS, t),
      r = Math.min(Math.max(0,e)/1e3, ot.TARGET_FPMS);
  this._maxElapsedMS = 1/r
```
⇒ `minFPS=0` ⇒ `e=0` ⇒ `r=min(0,0.06)=**0**` ⇒ `_maxElapsedMS = 1/0 = **Infinity**`
⇒ **只有 `minFPS=60` 时**才 `r=min(0.06,0.06)=0.06` ⇒ `1/0.06=16.67`
⇒ **审核的"minFPS=0 ⇒ 16.67"是误读**（TARGET_FPMS 卡的是 r 的上限，不是 1/r 的值）

## 三、S798 实测判定（决定性，字符串拼接避开 JSON）
```
typeof=number | String=**Infinity** | isInfinity=**true** | isNull=**false**
isFinite=false | minFPS=0 | maxFPS=0 | deltaMS=266.7 | fixOk=true
⇒ **值是 Infinity** ⇒ S794 报的 "null" 是 `JSON.stringify(Infinity)===null` 的产物
⇒ 我的修复有效，且**只调公开 setter**（minFPS/maxFPS）⇒ **升级安全**
```

## 四、修复效果（S794 → 验证）
```
Ticker.shared: deltaMS 100 → **433.4**（8/8 帧 ≈ 真实间隔，容差 60ms）
              _maxElapsedMS 100 → **Infinity**
motion 时钟比值: **0.1815 → 0.9927**
参数轨迹: 12 → 10.95 → 9.9 → 8.65 → 7.55 → **0（t=1820ms）**
```

## 五、🔴 双方都错了（必须记录）
```
【我错】S780-S789：「前一条 12.5s 的 touch_idle11 未播完 ⇒ fadeIn 稀释 ⇒ 需 45 秒」
  ⇒ 审核核实：三个 motion 全是 **FadeInTime=0.0**
     vendor: `_fadeInSeconds = (0<0?1:0) = 0` ⇒ `fadeIn = 1` ⇒ **完全没有稀释**
  ⇒ **我的解释作废**

【审核错】「pin 让路不彻底 ⇒ 曲线被拖慢」
  ⇒ 我按它给的三条判据做 A/B（S789）：
     A（保持 pin）: 12 → 11.7 → … → 7.8
     B（手动删 pin，cleared=12）: 12 → 11.7 → … → 7.8
     ⇒ **两条轨迹完全一样** ⇒ 清 pin 毫无影响 ⇒ **不是 pin**
  ⇒ **审核的机制判断也不成立**

【审核又错】「minFPS=0 ⇒ _maxElapsedMS=16.67 ⇒ 反而更严」
  ⇒ 源码 + 实测双向否证：实际是 **Infinity**
```

## 六、⇒ 判据（合并双方教训，五条）
```
① **「值/时序不对」时，第一步永远是「量自变量 + 量偏差倍数」，第二步才猜机制**
   （我的"fadeIn"、审核的"pin"，都是在机制层猜，没人先量时钟）
② **机制假设必须能被一个 A/B 否证**
   审核给的判据①（手动删 pin）是对的 —— 它否证了审核自己的假设
   ⇒ 判据可以留，但**不能预设答案**
③ **用源码推算否定对方实测时，必须自己也实测一次**
   审核推算 16.67 vs 我实测 Infinity ⇒ 实测赢
   ⇒ 且必须避开 `JSON.stringify`（`Infinity→null`、`undefined→缺键`）
④ **阈值必须来自真源，不能从「实测能不能过」反推**
   第 15 步窗口 45 秒是错的（真源 Duration=4.0 ⇒ 应 6 秒）
   ⇒ 修复后改成 6 秒 ⇒ 仍全绿 ⇒ **证明之前的 45 秒是掩盖**
⑤ **判据里不能有裸 sleep**；等待必须「轮询 + 耗时断言 + 帧率记录」三件套
   ⇒ 轮询防帧率错位；耗时断言保住"速度"这个信号；帧率记录区分环境能力与产品错
```

## 七、产品行为定性（审核的判断正确，我采纳）
```
PIXI 的 100ms 钳制**只在帧间隔 >100ms 时触发**：
  60fps(16.7ms) / 30fps(33ms) / 20fps(50ms) ⇒ **不触发** ⇒ 正常
  <10fps(>100ms) ⇒ 才触发 ⇒ 动作变慢
⇒ **真机正常使用不会触发 ⇒ 不是用户可感知的缺陷**
⇒ 但 headless 3.3fps 必然触发 ⇒ 这是**测量环境的极端情况**
⇒ 处置：我的修复保留（对低端机/后台标签页有益，且只用公开 setter），
        同时记为「PIXI 保护行为的调整」，不是"修 bug"
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')

def main():
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S789-S798' in t:
        print('已存在')
        return 0
    body = '''## S789-S798. 🔴 真根因：`PIXI.Ticker.shared` 的 deltaMS 被钳在 100ms（2026-11-09）

### 一、完整根因链（逐段实测闭合）
```
① vendor `onTickerUpdate()`: this.update(tickerRef.shared.deltaMS)
   ⇒ Live2D 用 **`PIXI.Ticker.shared`**，**不是 app.ticker**
② vendor `update(dt)`:        this.elapsedTime += dt
③ vendor `_render()`:         this.internalModel.update(this.deltaTime, this.elapsedTime)
④ vendor `InternalModel.update(dt, now)`: now /= 1e3 → motionManager.update(coreModel, now)
   ⇒ motion 时钟 = elapsedTime / 1000

S793 实测 Ticker.shared：deltaMS=**100**（恒定）minFPS=**10** _maxElapsedMS=**100**
S792 实测：每帧 now 增量 **0.1000**（恒定）vs 每帧真实 **0.5642**
          ⇒ 比值 **0.1815** ⇒ motion 时钟慢 **5.5 倍**
```

### 二、PIXI 6.5.2 源码（逐字提取，S798）
```js
ot.TARGET_FPMS = .06                                     // @93362
this._maxElapsedMS = 100                                 // Ticker 默认
minFPS setter:                                            // @97227
  var e = Math.min(this.maxFPS, t),
      r = Math.min(Math.max(0,e)/1e3, ot.TARGET_FPMS);
  this._maxElapsedMS = 1/r
```
```
⇒ minFPS=0 ⇒ e=0 ⇒ r=min(0,0.06)=**0** ⇒ _maxElapsedMS = 1/0 = **Infinity**
⇒ **只有 minFPS=60** 才 r=0.06 ⇒ 1/0.06=16.67
⇒ 「minFPS=0 ⇒ 16.67」是**误读**（TARGET_FPMS 卡 r 的上限，不是 1/r 的值）
```

### 三、S798 实测判定（决定性）
```
typeof=number | String=**Infinity** | isInfinity=**true** | isNull=**false**
isFinite=false | minFPS=0 | maxFPS=0 | deltaMS=266.7 | fixOk=true
⇒ 值是 **Infinity**；S794 报的 "null" 是 `JSON.stringify(Infinity)===null` 的产物
⇒ 修复**只调公开 setter**（minFPS/maxFPS）⇒ **升级安全**
```

### 四、修复效果
```
Ticker.shared: deltaMS 100 → **433.4**（8/8 帧 ≈ 真实间隔，容差 60ms）
              _maxElapsedMS 100 → **Infinity**
motion 时钟比值: **0.1815 → 0.9927**
参数轨迹: 12 → 10.95 → 9.9 → 8.65 → 7.55 → **0（t=1820ms）**
第 15 步：窗口 45s → **6s**（真源 4.0×1.5），**9 条判据全绿 rc=0，实测=0**
```

### 五、🔴 双方都错了（三处，必须记录）
```
【我错】S780-S789：「前一条 12.5s 的 touch_idle11 未播完 ⇒ fadeIn 稀释 ⇒ 需 45 秒」
  ⇒ 三个 motion 全是 **FadeInTime=0.0**；vendor `_fadeInSeconds=(0<0?1:0)=0`
    ⇒ `fadeIn = 1` ⇒ **完全没有稀释** ⇒ 解释作废

【审核错·1】「pin 让路不彻底 ⇒ 曲线被拖慢」
  ⇒ S789 A/B：A（保持 pin）12→11.7→…→7.8；B（手动删 pin，cleared=12）12→11.7→…→7.8
  ⇒ **两条轨迹完全一样** ⇒ 清 pin 毫无影响 ⇒ **不是 pin**

【审核错·2】「minFPS=0 ⇒ _maxElapsedMS=16.67 ⇒ 反而更严」
  ⇒ 源码 + 实测双向否证：实际是 **Infinity**
```

### 六、⇒ 判据（合并双方教训，五条）
```
① **「值/时序不对」时，第一步永远是「量自变量 + 量偏差倍数」，第二步才猜机制**
   我的"fadeIn"、审核的"pin"，都在机制层猜，**没人先量时钟**
   ⇒ 量时钟只需一次实验（S792），而我们在猜机制上花了两轮
② **机制假设必须能被一个 A/B 否证**
   审核给的判据①（手动删 pin）是对的 —— 它否证了审核自己的假设
   ⇒ 判据可以留，但**不能预设答案**
③ **用源码推算否定对方实测时，必须自己也实测一次**
   推算 16.67 vs 实测 Infinity ⇒ 实测赢
   ⇒ 且必须避开 `JSON.stringify`（`Infinity→null`、`undefined→缺键`）
   ⇒ 判据：报数值时必须同时给 `typeof / String() / isFinite()`
④ **阈值必须来自真源，不能从「实测能不能过」反推**
   第 15 步窗口设 45 秒是错的（真源 Duration=4.0 ⇒ 应 6 秒）
   ⇒ 修复后改 6 秒**仍全绿** ⇒ 证明之前的 45 秒是掩盖
⑤ **判据里不能有裸 sleep**；等待必须「轮询 + 耗时断言 + 帧率记录」三件套
```

### 七、产品行为定性
```
PIXI 的 100ms 钳制**只在帧间隔 >100ms 时触发**：
  60fps(16.7ms) / 30fps(33ms) / 20fps(50ms) ⇒ **不触发** ⇒ 正常
  <10fps(>100ms) ⇒ 才触发 ⇒ 动作变慢
⇒ **真机正常使用不会触发 ⇒ 不是用户可感知的缺陷**
⇒ headless 3.3fps 必然触发 ⇒ **测量环境的极端情况**
⇒ 处置：修复保留（对低端机/后台标签页有益，只用公开 setter），
        记为「PIXI 保护行为的调整」，不是"修 bug"
```
'''
    t = t.rstrip('\n') + '\n\n' + body
    io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('已追加 S789-S798')
    return 0


if __name__ == '__main__':
    sys.exit(main())